"""Compact half-wall triangles, surface Cp and local steady field streamlines."""

import numpy as np
from scipy.spatial import cKDTree
from runtime536 import mesh517, write


def capture(job, sim, tag, data):
    m = sim.m
    pressure = job.g.read("p")
    velocity = job.g.read("u").reshape(-1, 3)[: m.n]
    sizes, pts = mesh517.wall(job.pm)
    first = np.cumsum(sizes) - sizes
    i = np.repeat(np.arange(len(first)), sizes - 2)
    start = first[i]
    mid = start + 1 + np.arange(len(i)) - np.repeat(np.cumsum(sizes - 2) - (sizes - 2), sizes - 2)
    triangles = pts[np.stack([start, mid, mid + 1], axis=1)]
    cp = pressure[m.owner[m.patch == 4]][i] / 112.5
    out = np.column_stack([triangles.reshape(-1, 9) * 10000, cp.clip(-12, 12) * 1000])
    if not np.isfinite(out).all() or abs(out).max() > 32767:
        raise ValueError("Invalid pressure snapshot")
    f = job.folder / "wall.tmp"
    np.rint(out).astype("<i2").tofile(f)
    xyz = m.cell.reshape(-1, 5)[:, :3]
    tree = cKDTree(xyz)
    p = job.p
    cy = p["station"]
    cz = p["pivotZ"]
    cx, _, pz = job.model["belly"]["cameraPoint"]
    seeds = []
    names = ["Camera", "Pod", "Tractor", "Wing", "Wingtip", "Rear bridge", "H-tail"]
    for j, (x, y, z) in enumerate(
        [
            (cx + 32, 14, pz),
            (180, 50, -185),
            (p["pivotX"] - 60, cy, cz),
            (185, cy + 118, p["wingZ"]),
            (170, p["span"] / 2 - 25, p["wingZ"] + p["tip"] / 2),
            (p["rearX"] + 18, 16, p["rearZ"] - 22),
            (p["tailX"] + 60, p["boom"], -48),
        ]
    ):
        for a in (-24, 0, 24):
            for b in (-40, -20, 0, 20, 40):
                seeds.append([j, x, abs(y + a), z + b])
    pos = np.array(seeds)[:, 1:] / 1000
    paths = [[] for _ in seeds]
    alive = np.ones(len(pos), bool)
    for _ in range(125):
        d, idx = tree.query(pos, k=4)
        w = 1 / (1e-9 + d**2)
        u = (velocity[idx] * w[:, :, None]).sum(axis=1) / w.sum(axis=1)[:, None]
        speed = np.linalg.norm(u, axis=1)
        alive &= (speed > 0.12) & (d[:, 0] < 0.045) & (pos[:, 0] < 1.34) & (pos[:, 1] >= 0)
        if not alive.any():
            break
        for k in np.flatnonzero(alive):
            paths[k].append(
                [*np.rint(pos[k] * 1000).astype(int).tolist(), round(float(speed[k]), 2)]
            )
        pos[alive] += u[alive] * 0.011 / speed[alive, None]
    f.replace(job.folder / "wall.bin")
    write(
        job.folder / "flow.json",
        dict(
            tag=tag,
            steps=data["steps"],
            zones=names,
            lines=[[s[0], r] for s, r in zip(seeds, paths) if len(r) > 2],
        ),
    )
