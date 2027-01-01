"""Local interior-only relocation of thin cells reported by OpenFOAM."""

import re, numpy as np
import split517 as split


def flagged(pm):
    path = pm / "sets/underdeterminedCells"
    buf = path.read_bytes()
    small = re.search(rb"\n(\d+)\(([\s\d]+)\)", buf)
    if small:
        ids = np.fromstring(small[2].decode(), sep=" ", dtype=np.int32)
        if len(ids) != int(small[1]):
            raise ValueError("Unexpected cell set")
    else:
        ids = split._array(buf)[0]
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
