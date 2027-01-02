"""Close and unite the generated parametric surface, millimetres to metres."""

import json, sys, hashlib
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
import manifold3d as m

M = m.Manifold


def loft(rings, axis):
    a = np.array(rings, float)
    # Traverse CCW looking towards the start face along negative extrusion.
    axes = [(axis + 1) % 3, (axis + 2) % 3]

    def polygon(r):
        return np.ascontiguousarray(r[:, axes])

    x, y = polygon(a[0]).T
    if (x @ np.roll(y, -1) - y @ np.roll(x, -1)) < 0:
        a = a[:, ::-1].copy()
    N, K, _ = a.shape
    f = []
    for j in range(N - 1):
        for k in range(K):
            p = j * K + k
            q = j * K + (k + 1) % K
            f.extend([[p, q, q + K], [p, q + K, p + K]])
    f.extend(m.triangulate([polygon(a[0])], allow_convex=False)[:, ::-1])
    f.extend(m.triangulate([polygon(a[-1])], allow_convex=False) + (N - 1) * K)
    obj = M(m.Mesh64(np.ascontiguousarray(a.reshape(-1, 3)), np.array(f, np.uint64)))
    assert obj.status() == m.Error.NoError and obj.volume() > 0, obj.status()
    return obj


def component(p):
    if p["type"] == "tube":
        a, b = np.array(p["a"]), np.array(p["b"])
        axis = b - a
        L = np.linalg.norm(axis)
        ez = axis / L
        ex = np.cross(ez, np.eye(3)[np.argmin(abs(ez))])
        ex /= np.linalg.norm(ex)
        return M.cylinder(L, p["r"], quality=20).transform(
            np.column_stack((ex, np.cross(ez, ex), ez, a))
        )
    size = np.array(p["size"], float)
    pos = np.array(p["c"], float)
    rot = Rotation.from_euler("XYZ", p["rotation"]).as_matrix()
    if "Skid_Post" in p["name"]:
        size[2] += 0.4  # add 0.2 mm joint engagement
    if "Bridge_Fairing" in p["name"]:
        size[2] += 0.3  # avoid coincident surfaces
    if p["group"] in ["elevator", "rudder"]:
        size[0] += 6
        pos -= rot[:, 0] * 3  # bridge 3.5 mm neutral control gap
    r = min(p["fillet"], min(size) * 0.48)
    if "Skid_Post" in p["name"]:
        r = 2.9
    if r > 0:
        dirs = np.array(np.meshgrid([-1.0, 1.0], [-1.0, 1.0], [-1.0, 1.0])).reshape(3, -1).T
        pts = np.array(M.sphere(r, 12).to_mesh64().vert_properties)
        obj = M.hull_points((dirs[:, None, :] * (size * 0.5 - r) + pts).reshape(-1, 3))
    else:
        obj = M.cube(size, center=True)
    return obj.transform(np.column_stack((rot, pos)))


def airskin(data, out, tol=0.02):
    parts = data["parts"]
    wings = [p["sections"] for p in parts if p["group"] == "wing"]
    wing = loft(wings[0][::-1] + wings[1][1:], 1)
    pod = loft(next(p["sections"] for p in parts if p["group"] == "hull"), 0)
    name = data["p"].get("podShape", "legacy")
    fixed = name != "legacy"
    if fixed:
        from pods520 import MODULES

        if name not in MODULES:
            raise ValueError("unknown pod")
        with np.load(
            Path(__file__).parent / "models520" / (name + ".npz"), allow_pickle=False
        ) as src:
            pod = M(
                m.Mesh64(
                    np.ascontiguousarray(src["v"], dtype=np.float64),
                    np.ascontiguousarray(src["f"], dtype=np.uint64),
                )
            )
        if pod.status() != m.Error.NoError or pod.volume() <= 0:
            raise ValueError("Invalid pod solid")
    solids = [pod, wing]
    omitted = []
    for p in parts:
        if fixed and p["group"] in ("hull", "camera", "fins", "collar", "duct"):
            continue
        if p["type"] == "loft":
            if p.get("family") == "vertical" and p["group"] in ("tail", "rudder"):
                rows = np.array(p["sections"], float)
                if p["group"] == "rudder":
                    # Bridge the 3.5 mm neutral gap just as the stock rudder
                    # does, fading the 6 mm overlap to zero at the aft edge.
                    x = rows[:, :, 0]
                    x -= 6 * (x.max(axis=1, keepdims=True) - x) / np.ptp(x, axis=1, keepdims=True)
                solids.append(loft(rows, 2))
            elif p["group"] == "fins":
                solids.append(loft(p["sections"][::-1], 2))
            elif p["group"] == "collar" or p["name"] == "Camera_Afterbody":
                solids.append(loft(p["sections"], 0))
            continue
        if p["group"] in ["detail", "spar", "payload"] or "Blade" in p["name"]:
            omitted.append(p["name"])
            continue
        solids.append(component(p))
    total = M.batch_boolean(solids, m.OpType.Add)
    assert total.status() == m.Error.NoError
    # Subtract continuous air passages after uniting the pod, mouth collars
    # and attachments. Extend the cutters past the lip planes for a true through hole.
    paths = [] if fixed else data.get("ductPaths", [])
    closed = total.volume()
    cuts = []
    for i, path in enumerate(paths):
        rows = np.array(path, float)
        if not np.all(np.diff(rows[:, 0]) > 0):
            raise ValueError("Bad path direction")
        twin = data["p"]["duct"] == "twin"
        first, last = rows[0].copy(), rows[-1].copy()
        first[0] -= 3.1 if twin and i else 12.0
        last[0] += 1.7 if twin and not i else 9.0
        R = np.vstack([first, rows, last])
        t = np.arange(48) * np.pi / 24.0
        y, z = np.cos(t), np.sin(t)
        rings = []
        for x, b, c, w, h, e in R:
            factor = 0.5 * (abs(y) ** e + abs(z) ** e) ** (-1.0 / e)
            rings.append(
                np.column_stack([np.full_like(t, x), b + w * y * factor, c + h * z * factor])
            )
        cuts.append(loft(rings, 0))
    if cuts:
        total = total - M.batch_boolean(cuts, m.OpType.Add)
        if total.status() != m.Error.NoError or total.volume() >= closed:
            raise ValueError("No duct subtraction")
    components = total.decompose()
    obj = total.simplify(tol)
    tri = obj.to_mesh64()
    pts = np.array(tri.vert_properties)[:, :3] * 0.001
    xyz = pts[tri.tri_verts]
    normal = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    area = np.linalg.norm(normal, axis=1)
    assert area.min() > 0
    with open(out, "w") as fh:
        print("solid body", file=fh)
        for n, t in zip(normal / area[:, None], xyz):
            fh.write("facet normal %.11g %.11g %.11g\nouter loop\n" % tuple(n))
            for p in t:
                fh.write("vertex %.11g %.11g %.11g\n" % tuple(p))
            fh.write("endloop\nendfacet\n")
        fh.write("endsolid body\n")
    return dict(
        id=data["id"],
        simplify_mm=float(tol),
        faces=len(xyz),
        surface_m2=area.sum() / 2,
        volume_m3=obj.volume() * 1e-9,
        bounds_m=[pts.min(0).tolist(), pts.max(0).tolist()],
        omitted=omitted,
        sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
        closed_components=len(components),
        removed_mm3=closed - total.volume(),
        duct_count=len(data.get("ductPaths", [])),
        genus=obj.genus(),
        fin_count=sum(p["group"] == "fins" for p in parts),
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    out = root / "case/constant/triSurface/body.stl"
    out.parent.mkdir(exist_ok=True, parents=True)
    summary = airskin(json.loads((root / "model.json").read_text()), out)
    print(summary)
    (root / "surface.json").write_text(json.dumps(summary, indent=2))
