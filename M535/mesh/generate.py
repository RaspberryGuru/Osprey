"""One isolated mesh worker. No simulation fields or parent wakes enter this process."""

import os, sys, shutil, subprocess, json
from pathlib import Path
import numpy as np
import mesh517 as mesh, pop517 as pop, powered, solver517, passage87, podwall87


def loads(root, p):
    key = p.get("pitch", 10)
    js = """const L=require('./cli'),p=L.db.find(p=>p.id==='apce_12x'+process.argv[1]);
    let rows=[];
    for(let i=12;i<=26;i++){
      let c={...L.BASE,drag:i/2,kv:585,R:.0435,i0:1},v=L.evaluate(p,c);
      if(!v.ok)continue;
      let disk=L.diskCase(v,c,L.db).disks[1];
      rows.push({disk,rpm:v.rpm,pack:v.total});
    }
    console.log(JSON.stringify(rows));"""
    rows = json.loads(
        subprocess.check_output(["node", "-e", js, str(key)], cwd=powered.home / "power")
    )
    xyz = powered.hub(p)
    zero = root / "case/0"
    C, V = powered.field(zero / "C", 3), powered.field(zero / "V")
    idx = np.flatnonzero(
        (np.abs(C[:, 0] - xyz[0]) <= 0.01001)
        & (np.hypot(C[:, 1] - xyz[1], C[:, 2] - xyz[2]) < 0.153)
    )
    curves = []
    a = []
    for r in rows:
        disk = r["disk"]
        disk.update(center=xyz.tolist(), spin=p.get("spin", -1))
        try:
            source = powered.map_disks(dict(rho=1.204, disks=[disk]), C[idx], V[idx])[
                "acceleration_m_s2"
            ]
        except ValueError as ex:
            raise mesh.MeshReject(str(ex)) from ex
        a.append(source)
        curves.append([disk["thrust"], r["rpm"], r["pack"]])
    curve = np.array(curves)
    if (
        len(curve) < 3
        or not curve[0, 0] < 4.393 < curve[-1, 0]
        or np.max(np.diff(curve[:, 0])) > 0.251
    ):
        raise mesh.MeshReject("Insufficient continuous support in propeller map")
    np.savez(root / "loading.npz", idx=idx, a=np.array(a, dtype=np.float32), curve=curve)
    src = np.zeros_like(C)
    src[idx] = a[np.argmin(abs(curve[:, 0] - 4.393))]
    powered.forcing.install_source(root / "case", src)
    return curve.tolist()


def build(root, row):
    env = os.environ.copy()
    env.pop("PWD", None)
    mass = pop.build(row, root)
    model = powered.load(root / "model.json")
    p = model["p"]
    mesh.prepare(root, env)
    grid = powered.finish(root, env, p)
    walls = podwall87.check(root, model)
    route = passage87.verify(root, model)
    curve = loads(root, p)
    solver517._prepare(root, "cruise", 320)
    return dict(
        grid=grid,
        wall=walls,
        passage=route,
        curve=curve,
        weight_N=mass["g"] * 0.00980665,
        cg_mm=mass["cg"],
    )


if __name__ == "__main__":
    directory = Path(sys.argv[1]).resolve()
    rows = json.loads((directory / "requests.json").read_text())
    rejects = []
    for row in rows:
        folder = directory / "generated"
        try:
            report = build(folder, row)
        except (pop.InvalidGeometry, mesh.MeshReject, subprocess.CalledProcessError) as ex:
            rejects.append(dict(id=row["id"], reason=str(ex)[-500:]))
            print("  Mesh rejected", row["id"], rejects[-1]["reason"][-155:], flush=True)
            (directory / "rejects.json").write_text(json.dumps(rejects))
            if folder.exists():
                shutil.rmtree(folder)
            continue
        print("  Mesh ready", row["id"], report["grid"]["cells"], "cells", flush=True)
        (directory / "accepted.json").write_text(
            json.dumps(dict(row=row, report=report, rejects=rejects), allow_nan=False)
        )
        break
    else:
        (directory / "failed.json").write_text(json.dumps(rejects))
