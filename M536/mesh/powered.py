import json, subprocess
import numpy as np
from pathlib import Path
import mesh517 as mesh, split517 as split, solver517 as solver, native520 as forcing
from power.disk_source import map_disks

home = Path(__file__).parent.resolve()


def load(p):
    return json.loads(p.read_text())


def field(p, n=1):
    return solver._array(p, "<f8", n, field=True)[0]


def hub(p):
    if p["tilt"] != 0 or p["prop"] != 12 or p["blades"] != 2:
        raise ValueError("Powered configuration mismatch")
    return np.array([p["pivotX"] - 110, p["station"], p["pivotZ"]]) * 0.001


def nonhex(pm, select, level, own, nei):
    # hexRef8 counts unique corner vertices at or below the cell level.
    # A split neighbouring face can increase a prism's face count to six
    # or more, so face count alone is insufficient.
    bad = np.zeros_like(select)
    if not select.any():
        return bad
    pf = split._read(pm / "pointLevel")
    off, v = split._faces(pm)
    left = np.flatnonzero(select[own])
    right = np.flatnonzero(select[nei])
    f = np.r_[left, right]
    cell = np.r_[own[left], nei[right]]
    sizes = off[f + 1] - off[f]
    c = np.repeat(cell, sizes)
    pt = v[np.repeat(off[f] - np.cumsum(sizes) + sizes, sizes) + np.arange(len(c))]
    mask = pf[pt] <= level[c]
    stride = np.int64(len(pf))
    pairs = np.unique(c[mask].astype(np.int64) * stride + pt[mask])
    bad[select] = np.bincount(pairs // stride, minlength=len(select))[select] != 8
    return bad


def finish(root, env, p, disk_level=6):
    X, Y, Z = hub(p)
    pm = root / "case/constant/polyMesh"
    ref = load(root / "mesh.json")
    stages = []
    skipped = []
    assert ref["mode"] == "cruise" and ref["standard_ok"]
    for i in range(len(stages), 8):
        (x, y, z), level, own, nei, nf = split.centers_from_faces(pm)
        half = 0.125 * np.exp2(-level.astype(float))
        r = np.hypot(y - Y, z - Z)
        slab = (abs(x - X) < 0.020 + half) & (r < 0.164 + 1.42 * half)
        hood = (abs(x - X) < 0.055 + half) & (r < 0.175 + 1.42 * half)
        stream = (
            (x > X - 0.144 - half)
            & (x < p["tailX"] * 0.001 + 0.098 + half)
            & (r < 0.181 + 1.42 * half)
        )
        select = (slab & (level < disk_level)) | (hood & (level < 5)) | (stream & (level < 4))
        n, start = split._body(pm)
        select[own[start : start + n]] = False
        # A prism beside the nacelle is not a hexRef8 target. The padding
        # around the disk may include such cells. Keep them intact and check
        # the real volume centroids against the force support below.
        prisms = nonhex(pm, select, level, own, nei)
        if prisms.any():
            skipped.append(
                dict(
                    stage=i,
                    cells=int(prisms.sum()),
                    min_abs_x_mm=float(np.min(abs(x[prisms] - X)) * 1000),
                )
            )
            select[prisms] = False
        ids = np.flatnonzero(select)
        if not len(ids):
            break
        n0 = len(level)
        mesh.refine(root, env, pm, ids, "prop" + str(i), False)
        n1 = split._cells(pm)
        stages.append([n0, len(ids), n1])
        # refineHexMesh can insert edge midpoints on neighbouring polygons.
        # Hold the wall face count fixed, then check the resulting geometry.
        if split._body(pm)[0] != ref["wall_faces"]:
            raise mesh.MeshReject("Wall face count changed")
    else:
        raise mesh.MeshReject("Refinement incomplete")
    checked = mesh.inspect(root, env, "cruise", allow_relocation=True)
    if "relocation" in checked:
        checked["disk_relocation"] = checked.pop("relocation")
    stats = {**ref, **checked}
    stats.update(refinement=stages, disk_level=disk_level, unsplit_padding=skipped)
    (root / "mesh.json").write_text(json.dumps(stats))
    for fn in ["writeCellCentres", "writeCellVolumes"]:
        mesh.run(root, env, fn, ["postProcess", "-time", "0", "-func", fn])
    zero = root / "case/0"
    C = field(zero / "C", 3)
    V = field(zero / "V")
    assert len(C) == len(V) == stats["cells"]
    # Use the actual source annulus and exact volume centroids. Body wall
    # cells have always been kept intact to preserve prism layers. Record
    # their resolution separately and enforce the target on all other cells.
    radii = np.hypot(C[:, 1] - Y, C[:, 2] - Z)
    loaded = (np.abs(C[:, 0] - X) < 0.010) & (radii < 0.1524) & (radii >= 0.01524)
    wall = np.zeros(len(level), bool)
    wall[own[start : start + n]] = True
    free = loaded & ~wall
    if not free.any() or (level[free] < disk_level).any():
        raise mesh.MeshReject("Unrefined free cell in loaded disk")
    stats.update(
        loaded_min_free_level=int(level[free].min()),
        loaded_free_cells=int(free.sum()),
        loaded_wall_cells=int((wall & loaded).sum()),
        coarser_wall_cells=int((wall & loaded & (level < disk_level)).sum()),
    )
    (root / "mesh.json").write_text(json.dumps(stats))
    return stats


def power(key, thrust):
    js = """const L=require('./cli'),p=L.db.find(p=>p.id===process.argv[1]);
    let c={...L.BASE,drag:2*Number(process.argv[2])},v=L.evaluate(p,c);
    if(!v.ok)throw Error(v.reason);
    let d=L.diskCase(v,c,L.db),{p:discard,...alt}=L.evaluate(p,{...c,kv:585,R:.0435,i0:1});
    if(!alt.ok)throw Error(alt.reason);
    console.log(JSON.stringify({disks:d.disks,rho:d.rho,shape:d.diagnostics,settings:c,m900:d.result,m585:alt}));"""
    return json.loads(
        subprocess.check_output(["node", "-e", js, key, str(thrust)], cwd=home / "power")
    )


def install(root, base, params, thrust, install_source=forcing.install_source):
    try:
        data = power("apce_12x10", thrust)
    except subprocess.CalledProcessError as e:
        raise mesh.MeshReject("Outside propulsion map") from e
    disk = data.pop("disks")[1]
    assert disk["id"] == "starboard"
    disk.update(spin=-1, center=hub(params).tolist())
    # Elevator nodes move only aft of the disk. The rotor cells keep their original ordering.
    zero = base / "case/0"
    C, V = field(zero / "C", 3), field(zero / "V")
    if len(C) != split._cells(root / "case/constant/polyMesh"):
        raise RuntimeError("Disk ordering mismatch")
    try:
        ds = map_disks(dict(rho=1.204, disks=[disk]), C, V)
    except ValueError as ex:
        raise mesh.MeshReject(str(ex)) from ex
    a = ds["acceleration_m_s2"]
    diag = ds["diagnostics"][0]
    expected = V @ a
    if not np.allclose(expected, [thrust / 1.204, 0, 0], atol=1e-7):
        raise RuntimeError("Disk sign or total mismatch")
    return dict(
        source=install_source(root / "case", a),
        disk=diag,
        expected=expected.tolist(),
        motor=data["m585"],
    )
