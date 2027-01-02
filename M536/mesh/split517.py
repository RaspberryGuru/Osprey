"""Choose 2:1-balanced, off-wall wake cells on the A08 family v1912 base mesh."""

import numpy as np
import re


def _check(condition, msg):
    if not condition:
        raise RuntimeError("A08 family refinement: " + msg)


def _array(buf, dtype="<i4", width=1, offset=0):
    m = re.compile(rb"\n(\d+)\n\(").search(buf, offset)
    _check(m is not None, "expected v1912 binary list")
    a = np.frombuffer(buf, dtype, int(m[1]) * width, m.end())
    return a, m.end() + a.nbytes


def _read(path):
    return _array(path.read_bytes())[0]


def _points(pm):
    return _array((pm / "points").read_bytes(), "<f8", 3)[0].reshape(-1, 3)


def _faces(pm):
    buf = (pm / "faces").read_bytes()
    off, pos = _array(buf)
    ids = _array(buf, offset=pos)[0]
    _check(off[0] == 0 and off[-1] == len(ids), "invalid compact face file")
    return off, ids


def _body(pm):
    boundary = (pm / "boundary").read_text()
    m = re.search(r"\bbody\s*\{[^}]*nFaces\s+(\d+);\s*startFace\s+(\d+);", boundary)
    _check(m, "missing wall patch")
    return int(m[1]), int(m[2])


def _cells(pm):
    with (pm / "owner").open("rb") as f:
        m = re.search(rb"\bnCells:\s*(\d+)", f.read(2048))
    _check(m, "missing owner cell count")
    return int(m[1])


def _balance(mask, own, nei, level):
    """Drop fine cells whose coarser face neighbours would violate 2:1."""
    o = own[: len(nei)]
    edges = (level[o] != level[nei]) & (mask[o] | mask[nei])
    u, v = o[edges], nei[edges]
    high = level[u] > level[v]
    fine, coarse = np.where(high, u, v), np.where(high, v, u)
    while True:
        bad = mask[fine] & ~mask[coarse]
        if not bad.any():
            return np.flatnonzero(mask).astype("<i4")
        mask[fine[bad]] = False


def centers_from_faces(pm):
    level = _read(pm / "cellLevel")
    pl = _read(pm / "pointLevel")
    own, nei = [_read(pm / k) for k in ("owner", "neighbour")]
    xyz = _points(pm)
    off, ids = _faces(pm)
    _check(len(xyz) == len(pl) and len(level) == _cells(pm), "level metadata mismatch")
    width = np.diff(off)
    nf = np.bincount(own, minlength=len(level)) + np.bincount(nei, minlength=len(level))
    centers = np.empty((len(level), 3))
    for dim in range(3):
        fc = np.add.reduceat(xyz[ids, dim], off[:-1]) / width
        centers[:, dim] = (
            np.bincount(own, fc, minlength=len(level))
            + np.bincount(nei, fc[: len(nei)], minlength=len(level))
        ) / nf
    return centers.T, level, own, nei, nf


def wing_offsets(p):
    # Match M5.16 at reference, translate corridor for span, incidence station and dihedral.
    span = 0.5 * p["span"]
    dx = 0.89 * span * np.tan(np.deg2rad(p["sweep"])) + 0.75 * (
        p["chord"] * (0.11 + 0.89 * p["taper"]) - (260 * 0.11 + 190 * 0.89)
    )
    dz = p["wingZ"] + 60 + 0.89 * span * np.tan(np.deg2rad(p["dihedral"]))
    return span * 0.001, dx * 0.001, dz * 0.001


def select(pm, p):
    """Drop all adjacent-wall cells and any violating a 2:1 balance."""
    (x, y, z), level, own, nei, nf = centers_from_faces(pm)
    h = p["tailZ"] * 0.001
    b = p["boom"] * 0.001
    tl = (p["tailX"] - max(59, p["tailChord"] * 0.59)) * 0.001
    te = (p["tailX"] + max(93, p["tailChord"] * 0.93)) * 0.001
    span, dx, dz = wing_offsets(p)
    core = (x > 0.28) & (x < tl) & (y < b + 0.068) & (z > min(-0.115, h - 0.037)) & (z < h + 0.034)
    aft = (x > te) & (x < te + 0.32) & (y < b + 0.070) & (z > h - 0.037) & (z < h + 0.034)
    tip = (
        (x > 0.25 + dx)
        & (x < 0.82 + dx)
        & (y > span - 0.105)
        & (y < span + 0.065)
        & (z > -0.066 + dz)
        & (z < 0.03 + dz)
    )
    band = (x > tl - 0.178) & (x < tl) & (y < b - 0.005) & (z > h - 0.015) & (z < h + 0.016)
    mask = ((core | aft | tip) & (level <= 4)) | (band & (level == 5) & (nf == 6))
    n, start = _body(pm)
    wall = np.zeros(len(level), bool)
    wall[own[start : start + n]] = True
    near = wall.copy()
    near[own[: len(nei)][wall[nei]]] = True
    near[nei[wall[own[: len(nei)]]]] = True
    mask[near] = False
    selected = _balance(mask, own, nei, level)
    return selected


def swept(pm, p):
    # Cover both predicted wind directions with a common connected mesh.
    (x, y, z), level, own, nei, nf = centers_from_faces(pm)
    span, dx, dz = wing_offsets(p)
    half = 0.125 * np.exp2(-level.astype(float))
    slope = (30 / 3.6) / (15 * np.cos(np.deg2rad(2)))
    mask = (
        (x > 0.24 + dx - half)
        & (x < 0.835 + dx + half)
        & (z > -0.08 + dz - half)
        & (z < 0.05 + dz + half)
        & (level <= 4)
    )
    offset = np.abs(np.abs(y - (span - 0.0225)) - slope * (x - (0.25 + dx)))
    mask &= offset < 0.10 + (1 + slope) * half
    n, start = _body(pm)
    _check(not mask[own[start : start + n]].any(), "Unexpected wall selection")
    return np.flatnonzero(mask)
