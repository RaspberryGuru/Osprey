"""Inspect actual body patch faces at the moving camera and the exposed vane tips."""

from pathlib import Path
import numpy as np
import mesh517 as mesh


def check(base, model):
    sizes, vertices = mesh.wall(Path(base) / "case/constant/polyMesh")
    centers = 1000 * np.add.reduceat(vertices, np.cumsum(sizes) - sizes, axis=0) / sizes[:, None]
    x, y, z = centers.T
    p = model["p"]
    cx, _, cz = model["belly"]["cameraPoint"]
    # The lower half of the drum remains exposed over its width with any tilt.
    cam = (
        (abs(x - cx) < 21)
        & (y > 4)
        & (y < 26)
        & (z < cz - 8)
        & (abs(np.hypot(x - cx, z - cz) - 23) < 3)
    )
    n = int(cam.sum())
    mesh.require(n >= 8, "Camera absent or underresolved at requested location")
    fins = []
    for part in model["parts"]:
        if part["group"] != "fins":
            continue
        a = np.array(part["sections"])
        if a[0, :, 1].mean() < 0:
            continue
        # Last two rings at 97 and 100% of the span. Distances use CAD millimetres.
        tip = a[-2:].reshape(-1, 3)
        from scipy.spatial import cKDTree

        dist, _ = cKDTree(centers).query(tip)
        near = int(np.count_nonzero(dist < 2.5))
        mesh.require(near >= len(tip) * 0.60, "Missing or poorly resolved vane " + part["name"])
        fins.append(
            dict(
                part=part["name"],
                samples=len(dist),
                near=near,
                p95_mm=float(np.percentile(dist, 95)),
            )
        )
    mesh.require(2 * len(fins) == p["fins"], "Unexpected number of meshed fins")
    return dict(camera_faces_half=n, camera_pivot_mm=[cx, 0, cz], fins_half=fins)
