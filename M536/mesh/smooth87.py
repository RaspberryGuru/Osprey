"""Local interior-only relocation of thin cells reported by OpenFOAM."""

import re, numpy as np
import split517 as split


def flagged(pm, name="underdeterminedCells"):
    path = pm / "sets" / name
    buf = path.read_bytes()
    # OpenFOAM sets may store a short ASCII list on one or several lines,
    # even with a binary mesh. Never reinterpret ASCII digits as int32 labels.
    small = re.search(rb"\n(\d+)\s*\(([\s\d]+)\)", buf)
    if small:
        ids = np.fromstring(small[2].decode(), sep=" ", dtype=np.int64)
        if len(ids) != int(small[1]):
            raise ValueError("Unexpected cell set length")
    else:
        try:
            ids, end = split._array(buf)
        except (RuntimeError, ValueError) as exc:
            raise ValueError("Malformed cell set") from exc
        if not buf[end:].lstrip().startswith(b")"):
            raise ValueError("Cell set terminator missing")
    cells = split._cells(pm) if name == "underdeterminedCells" else len(split._read(pm / "owner"))
    if np.any(ids < 0) or np.any(ids >= cells) or np.unique(ids).size != ids.size:
        raise ValueError(f"Invalid or duplicate cell labels {ids[:5]} for {cells} cells")
    if not 1 <= len(ids) <= 40:
        raise ValueError("Excessive number of slivers")
    return sorted(ids.tolist())


def relocate(pm, targets, gain):
    src = pm / "points"
    raw = src.read_bytes()
    coords, end = split._array(raw, "<f8", 3)
    p = coords.reshape(-1, 3)
    off, ids = split._faces(pm)
    own = split._read(pm / "owner")
    nei = split._read(pm / "neighbour")
    n, b = split._body(pm)
    free = np.ones(len(p), bool)
    free[ids[off[b] : off[b + n]]] = False
    free[ids[off[len(nei)] : off[b]]] = False
    shift = np.zeros_like(p)
    mid = abs(p[:, 1]) < 1e-10
    # Permit tangential motion in the symmetry plane only. Other patches are frozen.
    free[mid] = True
    # Keep symmetry-plane vertices on the outer edges anchored.
    free[(abs(p[:, 0] + 3) < 0.01) | (abs(p[:, 0] - 6) < 0.01) | (abs(p[:, 2]) > 2.99)] = False
    free[ids[off[b] : off[b + n]]] = False
    for i in targets:
        f = np.r_[np.flatnonzero(own == i), np.flatnonzero(nei == i)]
        if not len(f):
            raise ValueError(f"Cell {i} has no incident faces")
        v = np.unique(np.concatenate([ids[off[t] : off[t + 1]] for t in f]))
        pts = p[v]
        q = pts - pts.mean(axis=0)
        normal = np.linalg.eigh(q.T @ q)[1][:, 0]
        if np.any(~free[v]):
            q = pts - pts[~free[v]].mean(axis=0)
        delta = (q @ normal)[:, None] * normal
        delta[~free[v]] = 0
        delta[mid[v], 1] = 0
        shift[v] += delta * gain
    distance = np.linalg.norm(shift, axis=1)
    # Damp the move of each free vertex independently. Never move a wall
    # point. The updated grid still has to pass both original quality gates.
    if not np.isfinite(distance).all():
        raise ValueError("Non-finite displacement")
    limited = int((distance > 0.000399).sum())
    if limited:
        shift *= np.minimum(1.0, 0.000399 / np.maximum(distance, 1.0e-15))[:, None]
        distance = np.linalg.norm(shift, axis=1)
    if distance.max() > 0.00040:
        raise ValueError("Excess displacement")
    if not distance.max():
        raise ValueError("No movable interior vertices")
    changed = p + shift
    assert np.array_equal(changed[~free], p[~free]) and np.array_equal(changed[mid, 1], p[mid, 1])
    src.write_bytes(raw[: end - p.nbytes] + changed.tobytes() + raw[end:])
    return dict(
        cells=targets,
        gain=gain,
        limited=limited,
        vertices=int(np.count_nonzero(distance)),
        max_mm=float(distance.max() * 1000),
    )


def relax_faces(pm, targets, gain):
    """Laplacian smoothing of only free vertices of the affected cells."""
    path = pm / "points"
    raw = path.read_bytes()
    coords, end = split._array(raw, "<f8", 3)
    p = coords.reshape(-1, 3)
    offsets, labels = split._faces(pm)
    own = split._read(pm / "owner")
    nei = split._read(pm / "neighbour")
    if any(i < 0 or i >= len(nei) for i in targets):
        raise ValueError("Expected internal face")
    cells = np.unique(np.r_[own[targets], nei[targets]])
    fids = np.union1d(np.flatnonzero(np.isin(own, cells)), np.flatnonzero(np.isin(nei, cells)))
    rings = [labels[offsets[i] : offsets[i + 1]] for i in fids]
    fixed = np.zeros(len(p), bool)
    fixed[labels[offsets[len(nei)] :]] = True
    if not rings:
        raise ValueError("No faces for local correction")
    ids = np.unique(np.concatenate(rings))
    ids = ids[~fixed[ids]]
    if not len(ids):
        raise ValueError("No free vertices at flagged faces")
    edges = np.concatenate([np.stack([r, np.roll(r, -1)], axis=1) for r in rings])
    edges = np.unique(np.sort(edges, axis=1), axis=0)
    xyz = p.copy()
    for i in ids:
        nbr = edges[(edges == i).any(axis=1)]
        delta = p[nbr[nbr != i]] - p[i]
        move = gain * delta.mean(axis=0)
        bound = min(0.000399, 0.18 * np.linalg.norm(delta, axis=1).min())
        xyz[i] += move * min(1.0, bound / max(np.linalg.norm(move), 1.0e-15))
    dist = np.linalg.norm(xyz[ids] - p[ids], axis=1)
    if not np.isfinite(dist).all() or dist.max() > 0.0004:
        raise ValueError("Invalid smoothing step")
    path.write_bytes(raw[: end - p.nbytes] + xyz.tobytes() + raw[end:])
    return dict(faces=targets, gain=gain, vertices=int(len(ids)), max_mm=float(dist.max() * 1000))
