"""M5.18.7. Test the meshed duct as a fluid region and sample signed volume flux.

All coordinates here are in mm. A half case represents both sides by reflection.
The topology screen runs before the solver. A second screen uses solver phi,
in m³/s with its native owner-to-neighbour sign, after the final center solve.
Only the elevator moves between these meshes. The nose and belly use the same
cell ordering, faces and points for every trim trial.
"""

from pathlib import Path
import re
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import mesh517 as mesh
import solver517 as solver


def _require(ok, reason):
    if not ok:
        raise mesh.MeshReject("Duct check: " + reason)


def _route(model):
    kind = model.get("p", {}).get("duct", "off")
    if kind in ("off", "fair"):
        return None
    paths = model.get("ductPaths")
    _require(
        kind in ("nose", "scoop", "twin")
        and isinstance(paths, (tuple, list))
        and len(paths) == {"nose": 1, "scoop": 2, "twin": 3}[kind],
        "missing or inconsistent path data",
    )
    rows = [np.asarray(r, dtype=float) for r in paths]
    for r in rows:
        _require(
            r.ndim == 2
            and r.shape[1] == 6
            and len(r) >= 2
            and np.isfinite(r).all()
            and (np.diff(r[:, 0]) > 0).all()
            and (r[:, 3:5] > 0).all()
            and (r[:, 5] >= 1).all(),
            "invalid section geometry",
        )
    if kind != "nose":
        a, b = rows[-2:]
        _require(
            a.shape == b.shape
            and np.allclose(a * [1, -1, 1, 1, 1, 1], b, rtol=0, atol=1e-5)
            and b[-1, 1] > 0,
            "paired openings must mirror across Y=0",
        )
    if kind != "scoop":
        _require(np.max(np.abs(rows[0][:, 1])) < 1e-5, "asymmetric route needs full-span CFD")
    if kind == "twin":
        _require(rows[0][-1, 0] >= rows[-1][0, 0] - 1e-6, "gap at fork")
    return kind, ([rows[0], rows[-1]] if kind == "twin" else [rows[-1]])


def _graph_component(mask, own, nei, seed):
    """Boolean mask for the face-connected fluid component containing seed."""
    ids = np.flatnonzero(mask)
    edge = mask[own] & mask[nei]
    local = np.empty(mask.size, dtype=np.int32)
    local[ids] = np.arange(ids.size)
    graph = csr_matrix(
        (np.ones(edge.sum(), np.int8), (local[own[edge]], local[nei[edge]])),
        shape=(ids.size, ids.size),
    )
    _, labels = connected_components(graph, directed=False)
    out = np.zeros(mask.size, bool)
    out[ids[labels == labels[local[seed]]]] = True
    return out


def _inspect(kind, rows, C, own, nei, rho=solver.RHO, phi=None, dome=False):
    # Restrict the graph to a local search box. An internal connection through
    # the lateral edge of the box disqualifies an apparently enclosed section.
    r = np.vstack(rows)
    a, b = rows[0][0, 0], rows[-1][-1, 0]
    L = b - a
    _require(L > 60, "route too short to sample")
    x = C[:, 0]
    inlet_pad = min(22.0, 0.12 * L)
    exit_pad = min(55.0, 0.20 * L)
    left, right = a + inlet_pad, b - exit_pad
    xcuts = [a + 0.23 * L, a + 0.47 * L, a + 0.72 * L]
    if kind == "twin":
        fork = rows[0][-1, 0]
        # Retain two trunk cuts. For a short branch take a third trunk
        # sample rather than measuring right at the fork or the lip.
        xcuts = [
            a + 0.27 * (fork - a),
            a + 0.62 * (fork - a),
            (fork + right) / 2 if right - fork > 34 else a + 0.82 * (fork - a),
        ]
    if dome:
        left, right = -487.0, -310.0
        xcuts = [-468.0, -405.0, -345.0]
    _require(all(left + 2 < q < right - 2 for q in xcuts), "no safe section planes")
    lo = (r[:, 1:3] - r[:, 3:5] / 2).min(0) - 20
    hi = (r[:, 1:3] + r[:, 3:5] / 2).max(0) + 20
    crop = (
        (x > a - 24)
        & (x < b + 24)
        & (C[:, 1] >= lo[0])
        & (C[:, 1] <= hi[0])
        & (C[:, 2] >= lo[1])
        & (C[:, 2] <= hi[1])
    )
    idx = np.flatnonzero(crop)
    _require(len(idx) > 0, "empty passage bounds")
    where = np.full(len(x), -1, dtype=np.int32)
    where[idx] = np.arange(len(idx))
    u, v = where[own], where[nei]
    active = (u >= 0) & (v >= 0)
    cut_edge = ~active & ((u >= 0) | (v >= 0))
    ii = np.flatnonzero(cut_edge)
    border = np.maximum(u[ii], v[ii])
    outside = np.where(u[ii] < 0, own[ii], nei[ii])
    border = border[(x[outside] > left) & (x[outside] < right)]
    indices = np.flatnonzero(active)
    u = u[indices]
    v = v[indices]
    x, y, z = C[idx].T
    distance = np.full(len(idx), np.inf)
    for i, path in enumerate(rows):
        sub = (x >= path[0, 0] if i else True) & (x <= path[-1, 0] if i < len(rows) - 1 else True)
        if np.isscalar(sub):
            sub = np.ones(len(x), bool)
        cy, cz, w, h, e = (np.interp(x[sub], path[:, 0], col) for col in path.T[1:])
        norm = ((np.abs(2 * (y[sub] - cy) / w)) ** e + (np.abs(2 * (z[sub] - cz) / h)) ** e) ** (
            1 / e
        )
        distance[sub] = np.minimum(distance[sub], norm)
    # Require an actual fluid path along the nominal lumen between exterior
    # cells ahead and aft of the lips. The constrained search prevents the
    # surrounding atmosphere from routing around a sealed cap.
    core = distance < 0.99
    internal = (x > left) & (x < right)
    first = np.flatnonzero(core & internal & (np.abs(x - xcuts[0]) < 8))
    _require(first.size > 0, "no fluid near the upstream section")
    seed = first[np.argmin(distance[first])]
    found = _graph_component(core, u, v, seed)
    _require(np.any(found & (x <= a - 5)), "no connected core to exterior upstream of the inlet")
    _require(np.any(found & (x >= b + 5)), "no connected core to exterior downstream of the exit")
    # Isolate the interior slab without imposing a lateral aperture mask.
    # Every cell contiguous to the bore must stay within the expected
    # envelope, including wall-adjacent cells. This also excludes exterior
    # faces from the integration on all three control surfaces.
    lumen = _graph_component(internal, u, v, seed)
    _require(
        not np.any(lumen[border]) and np.max(distance[lumen]) <= 1.65,
        "passage wall opens prematurely or connects to exterior flow",
    )
    _require(np.all(lumen[found & internal]), "disjoint passage in the measurement slab")
    links = lumen[u] & lumen[v]
    us, vs = u[links], v[links]
    records = []
    for q in xcuts:
        upstream = x < q
        crosses = upstream[us] != upstream[vs]
        count = int(crosses.sum())
        _require(count >= 3, f"only {count} crossing faces at X={q:.2f} mm")
        row = dict(x_mm=float(q), faces_half=count)
        if phi is not None:
            f = phi[indices[links][crosses]]
            # Each directed internal face occurs once. A flow from larger
            # to smaller X contributes a negative signed flux.
            positive = np.where(upstream[us[crosses]], f, -f) * 2e3 * rho
            row.update(
                mass_g_s=float(positive.sum()), reverse_g_s=float(-np.minimum(positive, 0).sum())
            )
        records.append(row)
    report = dict(
        kind=kind,
        connected=True,
        isolated=True,
        core_cells_half=int(found.sum()),
        slab_cells_half=int(lumen.sum()),
        slab_mm=[float(left), float(right)],
        cuts=records,
    )
    if phi is not None:
        rates = np.array([t["mass_g_s"] for t in records])
        mean = float(rates.mean())
        spread = float(np.ptp(rates))
        # The normalized range is symmetric and bounded even for reversed
        # cuts. A dead duct is flagged separately as unresolved.
        peak = float(np.max(np.abs(rates)))
        err = 100 * spread / peak if peak > 0 else None
        status = (
            "unresolved"
            if peak < 1.0e-6
            else "flow imbalance"
            if err > 5.0
            else "reverse flow"
            if mean < 0
            else "forward flow"
        )
        report.update(
            mass_g_s=mean,
            imbalance_pct=err,
            spread_g_s=spread,
            flow_status=status,
            rho_kg_m3=float(rho),
            symmetry_factor=2,
        )
    return report


def _run(base, model, job=None, steps=None):
    route = _route(model)
    if route is None:
        return None
    c = Path(base) / "case"
    pm = c / "constant/polyMesh"
    C = solver._array(c / "0/C", "<f8", 3, field=True)[0] * 1000.0
    own = solver._array(pm / "owner")[0]
    nei = solver._array(pm / "neighbour")[0]
    _require(
        len(own) > len(nei) > 0
        and min(own.min(), nei.min()) >= 0
        and max(own.max(), nei.max()) < len(C)
        and np.isfinite(C).all(),
        "invalid cell ordering",
    )
    _require(C[:, 1].min() >= -0.01, "expected starboard half mesh")
    phi = None
    if job is not None:
        case = Path(job) / "case"
        for name, arr in [("owner", own), ("neighbour", nei)]:
            if not np.array_equal(solver._array(case / "constant/polyMesh" / name)[0], arr):
                raise RuntimeError("Duct flux cell order changed after elevator motion")
        path = case / str(steps) / "phi"
        with path.open("rb") as f:
            head = f.read(2048)
        if not re.search(rb"dimensions\s*\[\s*0\s+3\s+-1\s+0\s+0\s+0\s+0\s*\]", head):
            raise RuntimeError("Expected volumetric face flux [m^3/s]")
        phi = solver._array(path, "<f8", field=True)[0]
        if len(phi) != len(nei) or not np.isfinite(phi).all():
            raise RuntimeError("Missing or corrupt internal face flux")
    return _inspect(
        *route,
        C,
        own[: len(nei)],
        nei,
        phi=phi,
        dome=model.get("p", {}).get("podShape", "legacy") != "legacy",
    )


def verify(base, model):
    """Check half-domain connectivity after powered.finish. None for a closed pod."""
    return _run(base, model)


def measure(base, job, model, steps):
    """Sample solver flux on the verified topology. None for a closed pod."""
    return _run(base, model, job, steps)
