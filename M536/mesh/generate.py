"""One isolated mesh worker. No simulation fields or parent wakes enter this process."""

import os, sys, shutil, subprocess, json
import evidence, feasibility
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


def build(root, row, event=None):
    if event is None:
        event = {}

    env = os.environ.copy()
    env.pop("PWD", None)
    mass = pop.build(row, root)
    model = powered.load(root / "model.json")
    p = model["p"]
    event.update(stage="surface", geometry_ok=True)

    def skin_ok(info):
        event.update(stage="volume", skin_ok=True)

    mesh.prepare(root, env, on_skin=skin_ok)
    event["stage"] = "disk_mesh"
    grid = powered.finish(root, env, p)
    event.update(stage="features", mesh_ok=True)
    walls = podwall87.check(root, model)
    route = passage87.verify(root, model)
    event["stage"] = "propulsion"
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


def process(directory):
    rows = json.loads((directory / "requests.json").read_text())
    ledger = directory / "attempts"
    ledger.mkdir(exist_ok=True)
    folder = directory / "generated"
    rejects = []
    seen = set()
    for base in rows:
        queue = [base]
        while queue:
            row = queue.pop(0)
            if row["key"] in seen:
                continue
            seen.add(row["key"])
            record = ledger / (row["id"] + ".json")
            event = json.loads(record.read_text()) if record.exists() else None
            if event and event["key"] != row["key"]:
                raise RuntimeError("Attempt signature mismatch")
            if not event or event.get("outcome") != "rejected":
                if event and event.get("outcome") != "accepted":
                    if "outcome" not in event:
                        event.update(
                            outcome="interrupted", reason="Worker ended before final label"
                        )
                    evidence.save(
                        ledger / (row["id"] + "-" + str(event["started"]) + ".json"), event
                    )
                if folder.exists():
                    shutil.rmtree(folder)
                event = evidence.start(folder, row)
                evidence.save(record, event)
                try:
                    report = build(folder, row, event)
                except (pop.InvalidGeometry, mesh.MeshReject) as exc:
                    if event["stage"] == "geometry" and (folder / "model.json").exists():
                        model = powered.load(folder / "model.json")
                        event["issues"] = model["belly"]["ductInfo"].get("issues", [])
                    evidence.finish(folder, event, str(exc) or type(exc).__name__)
                    evidence.save(record, event)
                except Exception as exc:
                    evidence.save(record, evidence.finish(folder, event, str(exc), fault=True))
                    raise
                else:
                    evidence.save(record, evidence.finish(folder, event))
                    print("  Mesh ready", row["id"], report["grid"]["cells"], "cells", flush=True)
                    evidence.save(
                        directory / "accepted.json", dict(row=row, report=report, rejects=rejects)
                    )
                    return
            reason = event["reason"]
            rejects.append(dict(id=row["id"], stage=event["stage"], reason=reason))
            if event["stage"] == "geometry" and row is base:
                queue.extend(feasibility.alternatives(row, reason, event.get("issues", [])))
            print("  Rejected", row["id"], event["stage"], reason[:350], flush=True)
            # Only retry parameter edits for actual geometry conflicts.
            if event["stage"] != "geometry":
                break
    evidence.save(directory / "failed.json", rejects)


if __name__ == "__main__":
    process(Path(sys.argv[1]).resolve())
