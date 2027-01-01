"""Run on one mesh and one adapter. No browser, daemon, or campaign state."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gc
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
from time import perf_counter as now
from native import ROOT, BASE, GPU, np, wgpu
from engine import Engine
from workers import ParallelBlood
import tiles
import bindings, solve

# M527 resolves its checksum manifest and .csv relative to its own folder.
previous = Path.cwd()
try:
    os.chdir(BASE)
    import bench
finally:
    os.chdir(previous)

SAMPLES = [1, 2, 3, 4, 241, 242, 243, 244]
CHECKS = {1, 4, 80, 160, 240, 320}


def project(rows, setup, conditions):
    if [r["step"] for r in rows] == list(range(1, 321)):
        seconds = setup + sum(r["wall"] for r in rows)
        result = dict(seconds=seconds, measured=True)
    else:
        if [r["step"] for r in rows] != SAMPLES:
            raise ValueError("Incomplete timing samples")
        cycles = bench.FOAM[:, 8]
        late = cycles[240:244].mean()
        alpha = float(np.clip((cycles[1:].mean() - late) / (cycles[1:4].mean() - late), 0, 1))
        early_s = [r["wall"] for r in rows[1:4]]
        late_s = [r["wall"] for r in rows[4:]]

        def estimate(fn):
            return setup + rows[0]["wall"] + 319 * (alpha * fn(early_s) + (1 - alpha) * fn(late_s))

        seconds = estimate(np.mean)
        result = dict(
            seconds=seconds,
            measured=False,
            early_weight=alpha,
            sensitivity_s=[estimate(min), estimate(max)],
        )
    result.update(
        conditions=conditions,
        serial_compute_minutes=seconds * conditions / 60,
        seconds_per_condition_for_5_min=300 / conditions,
    )
    return result


def save(report, path):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def cpu_control(lib, root, pool, workers, parallel):
    start = now()
    obj = (ParallelBlood if parallel else bindings.Library)(lib)
    sim = solve.Simple(obj, root)
    if parallel:
        obj.prepare(sim, pool, workers)
    setup = now() - start
    rows = []
    for step in SAMPLES:
        if step == 241:
            bench.restart(sim)
        t = now()
        r = sim.step()
        r.update(step=step, wall=now() - t, kind="colored" if parallel else "blood")
        if not np.isfinite(r["loads"]).all():
            raise ArithmeticError("CPU loads")
        rows.append(r)
        print(f"  {r['kind']:8} {step:3}  {r['wall']:.3f} s  {r['pressure']['cycles']:2} PCG")
    return setup, rows


def compare_loads(g, s, loads, weights):
    """Audit the device reduction using Blood on identical fields."""
    m = s.m
    p, u, gu, nut, mass = [g.read(key) for key in ("p", "u", "gu", "nut", "mass")]
    s.lib.call("fv_loads", m.owner, m.patch, m.face, m.cell, u, gu, p, nut, mass, s.reference, s.loads)
    err = abs(s.loads - np.asarray(loads))
    if not np.all(err[:3] < [0.001, 0.001, 0.0002]):
        raise ArithmeticError("Wall reduction mismatch " + str(err))
    ids, coeff = weights
    pressure_err = abs(coeff @ p[ids] - loads[4:7])
    if not np.all(pressure_err < [0.001, 0.001, 0.0002]):
        raise ArithmeticError("Precomputed pressure moment disagrees " + str(pressure_err))
    return err.tolist(), pressure_err.tolist()


def run(args, report, path, root, pool):
    os.chdir(BASE)
    bench.unpack(root)
    total = args.aircraft * args.conditions
    device_start = now()
    g = GPU(args.software)
    report["device_init_s"] = now() - device_start
    try:
        report["adapter"] = g.info
        print(g.info["device"], g.info["backend_type"], g.info["adapter_type"])
        if g.info["adapter_type"] == "CPU":
            print("SOFTWARE · functional validation only")
        report["geometry"] = tiles.probe(g, pool)
        for row in report["geometry"]["variants"]:
            print(f"  Tiles {row['rebuilt']:4}/{row['total']} · exact · {row['edit']}")
        report["geometry"]["allocated_bytes"] = sum(b.size for b in g.buffers.values())
        g.release()
        save(report, path)
        for parallel in [False, True]:
            setup, rows = cpu_control(args.library, root, pool, args.workers, parallel)
            group = rows[0]["kind"]
            err = np.mean([r["loads"][:3] for r in rows[4:]], axis=0) - bench.FOAM[240:244, 1:4].mean(
                axis=0
            )
            if not all(r["pressure"]["converged"] for r in rows) or not np.all(abs(err) < bench.TOL[:3]):
                raise ArithmeticError(group + " control failed")
            report[group] = dict(
                setup_s=setup, rows=rows, late_delta=err.tolist(), model=project(rows, setup, total)
            )
            save(report, path)
            gc.collect()
        t = now()
        s = solve.Simple(bindings.Library(args.library), root)
        start = now()
        engine = Engine(g, s, pool)
        engine.wall.result()
        g.q.on_submitted_work_done_sync()
        setup = now() - t
        rows = []
        full = args.mode == "full"
        report["resident"] = dict(
            setup_s=setup,
            mesh_s=start - t,
            colors=engine.sizes,
            rows=rows,
            setup_upload_bytes=g.upload,
            setup_download_bytes=g.download,
        )
        print("Native WebGPU ·", s.m.n, "cells ·", len(engine.sizes), "colours")
        for i in range(1, 321) if full else SAMPLES:
            if i == 241 and not full:
                bench.restart(s)
                engine.reset()
                g.q.on_submitted_work_done_sync()
                print("Restored step 240 · separate four-step sample")
            check = i in (CHECKS if full else {1, 4, 241, 244})
            try:
                row = engine.step(check)
            except ArithmeticError as exc:
                report["resident"]["failed_step"] = i
                report["resident"]["failed_sgs"] = engine.sgs
                raise ArithmeticError(f"step {i} · {exc}") from exc
            row.update(step=i)
            if check:
                t = now()
                n = g.download
                row["load_check_abs"], row["pressure_projection_abs"] = compare_loads(
                    g, s, row["loads"], engine.wall.result()
                )
                row["audit_s"] += now() - t
                row["download_bytes"] += g.download - n
            rows.append(row)
            for field, log in row["sgs"].items():
                if log["guarded_components"]:
                    print(
                        f"  Step {i} · FP32 correction check passed for {field} components {log['guarded_components']}"
                    )
            p = row["pressure"]
            l, d, m = row["loads"][:3]
            print(
                f"  {i:3}  {row['wall']:.3f} s  {p['cycles']:2} PCG  L {l:7.3f} N  D {d:7.3f} N  My {m:+.5f} Nm  "
                + ("ok" if p["converged"] else "HOLD")
            )
            if check or i % 20 == 0:
                save(report, path)
        report["audit"] = a = bench.audit(rows, full)
        report["status"] = a["status"]
        steady = [r for r in rows[1:] if "load_check_abs" not in r]
        traffic = [r["download_bytes"] + r["upload_bytes"] for r in steady]
        report["resident"].update(
            buffer_bytes=sum(b.size for b in g.buffers.values()),
            non_audit_bytes_median=float(np.median(traffic)),
            non_audit_bytes_max=max(traffic),
            stage_mean_s={
                name: np.mean([r["stages_s"][name] for r in steady]) for name in rows[0]["stages_s"]
            },
        )
        report["resident"]["total_api_bytes"] = g.upload + g.download
        print(a["status"], "· ordinary step median", int(np.median(traffic)), "API bytes")
        if a["status"] != "HOLD" and g.info["adapter_type"] != "CPU":
            model = project(rows, setup, total)
            report["resident"]["model"] = model
            print("Single condition · s including setup")
            for key in ["blood", "colored", "resident"]:
                v = report[key]["model"]
                print(
                    f"  {key:9} {v['seconds']:8.2f}  " + ("measured" if v["measured"] else "estimated")
                )
            print(
                f"{total} serial conditions · {model['serial_compute_minutes']:.1f} min excluding campaign overhead"
            )
            if sys.platform == "darwin" and not full:
                print(
                    "Compared with the earlier 144.49 s M5.27 Mac quick estimate ·",
                    f"{144.485971 / model['seconds']:.2f}× (indicative)",
                )
    finally:
        g.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("mode", choices=["quick", "full"], default="quick", nargs="?")
    parser.add_argument("--software", action="store_true", help="allow software Vulkan for validation")
    parser.add_argument("--workers", default=4, type=int)
    parser.add_argument("--aircraft", default=32, type=int)
    parser.add_argument("--conditions", default=6, type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    args.library = args.library.resolve()
    if not 1 <= args.workers <= 16 or min(args.aircraft, args.conditions) < 1:
        parser.error("Set 1–16 workers and positive aircraft and condition counts")
    name = f"Osprey-M528-{args.mode}.json"
    path = (args.out or (ROOT / name)).resolve()
    if path.suffix.lower() != ".json":
        parser.error("--out must name a JSON file")
    report = dict(
        test="Osprey M5.28",
        revision="5.28.1-sgs",
        mode=args.mode,
        status="INCOMPLETE",
        workers=args.workers,
        aircraft=args.aircraft,
        conditions_each=args.conditions,
        host=platform.platform(),
        python=sys.version,
        numpy=np.__version__,
        wgpu=wgpu.__version__,
        blood="0.0.28",
    )
    start = now()
    try:
        with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(args.workers) as pool:
            run(args, report, path, Path(temp), pool)
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="HOLD", error=type(exc).__name__ + " " + str(exc))
        raise
    finally:
        report["elapsed_s"] = now() - start
        save(report, path)
        print("Report", path)
    from report import render

    html = path.with_suffix(".html")
    if html != path:
        html.write_text(render(report), encoding="utf8")
        print("Offline summary", html)
    return int(report["status"] == "HOLD")


if __name__ == "__main__":
    sys.exit(main())
