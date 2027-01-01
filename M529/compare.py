"""M5.29.4–7 paired live benchmark. Both drivers use the same device and prewarmed mesh."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import platform
import sys
import tempfile
from statistics import median

import psutil

# Resolve M529 reporting before lanes adds the sibling solver directories.
from benchmark import save
from lanes import HERE, bench, now, np, prepare, restore, wgpu
from accelerated import variant
from queue_profile import ProfileLane
import scaling
from comparison_report import render_comparison

SAMPLES = [1, 2, 3, 4, 241, 242, 243, 244]
CHECKS = {1, 4, 80, 160, 240, 320}


def check_loads(e, loads):
    """Independent Blood force reduction using the same fields as M528."""
    s, g = e.sim, e.g
    m = s.m
    p, u, gu, nut, mass = [g.read(k) for k in ("p", "u", "gu", "nut", "mass")]
    s.lib.call("fv_loads", m.owner, m.patch, m.face, m.cell, u, gu, p, nut, mass, s.reference, s.loads)
    ids, weights = e.wall.result()
    errors = np.stack([abs(s.loads[:3] - np.asarray(loads[:3])), abs(weights @ p[ids] - loads[4:7])])
    if not (errors < scaling.LIMITS[:3]).all():
        raise ArithmeticError("Independent force reduction failed")
    return errors.tolist()


def configure(e, fast):
    g = e.g
    if g.pending_loads:
        raise RuntimeError("Stale force batch")
    g.load_group = (*e.forces, e.pcg.continuity) if fast else ()


def paired_step(row, ref):
    delta = scaling.check_step(row, ref)
    if row["pressure"]["restarts"] != ref["pressure"]["restarts"]:
        raise ArithmeticError("Restart count diverged")
    if row["guarded"] != ref["guarded"]:
        raise ArithmeticError("Guarded SGS decisions diverged")
    return delta.tolist()


def one(e, i, audit):
    g = e.g
    g.clear_stats()
    g.meter = True
    try:
        row = e.step(audit)
    finally:
        g.meter = False
    if not row["pressure"]["converged"]:
        raise ArithmeticError("Pressure iteration cap")
    row.update(
        step=i,
        guarded={k: v["guarded_components"] for k, v in row.pop("sgs").items()},
        reads=len(g.reads),
        read_bytes=sum(x[1] for x in g.reads),
        read_s=sum(x[2] for x in g.reads),
        dispatches=g.dispatches,
        compute_api_s=dict(g.api),
        compute_api_calls=dict(g.calls),
        lock_s=g.lock_s,
        write_s=g.write_s,
    )
    if audit:
        row["reduction_abs"] = check_loads(e, row["loads"])
    return row


def summarize(rows):
    return dict(
        steps=len(rows),
        seconds=sum(r["wall"] for r in rows),
        median_ms=median(r["wall"] for r in rows) * 1000,
        reads=sum(r["reads"] for r in rows),
        read_bytes=sum(r["read_bytes"] for r in rows),
        dispatches=sum(r["dispatches"] for r in rows),
        guarded_steps=sum(any(r["guarded"].values()) for r in rows),
        submits=sum(r["profile"]["submissions"] for r in rows),
        mean_stage_ms={
            key: 1000 * np.mean([r["stages_s"][key] for r in rows]) for key in rows[0]["stages_s"]
        },
    )


def trajectory(e, tag, states, report, save_progress):
    full = report["mode"] == "full"
    fast = tag == "candidate"
    configure(e, fast)
    rows = []
    report[tag] = dict(rows=rows)
    steps = range(1, 321) if full else SAMPLES
    for j, i in enumerate(steps):
        report["position"] = f"{tag} step {i}"
        if i == 1 or (not full and i == 241):
            restore(e.g, states[i])
            e.g.q.on_submitted_work_done_sync()
        audit = i in (CHECKS if full else {1, 4, 241, 244})
        try:
            row = one(e, i, audit)
        except ArithmeticError:
            report[tag]["failed_sgs"] = e.sgs
            raise
        rows.append(row)
        if fast:
            row["max_errors"] = paired_step(row, report["baseline"]["rows"][j])
        if not full or audit or i % 20 == 0:
            print(
                f"{tag:10}  {i:3} · {row['wall'] * 1e3:6.1f} ms · {row['reads']:2} waits · {row['pressure']['cycles']:2} PCG · lift {row['loads'][0]:7.3f} N"
            )
            save_progress()
    result = report[tag]
    result["summary"] = summarize(rows)
    result["openfoam"] = bench.audit(rows, full)
    if result["openfoam"]["status"] == "HOLD":
        raise ArithmeticError(tag + " OpenFOAM or Blood gate")
    print(tag, result["openfoam"]["status"], f"· {result['summary']['seconds']:.3f} s solver time")
    save_progress()


def costs(runs):
    by_width = []
    for n in sorted({r["width"] for r in runs}):
        group = [r for r in runs if r["width"] == n]
        workers = [l for r in group for b in r["batches"] for l in b["lanes"]]
        steps = sum(len(l["rows"]) for l in workers)
        mean = {
            k: sum(l["api_s"][k] for l in workers) * 1000 / steps
            for k in ("create", "record", "finish", "submit", "read")
        }
        mean["lock"] = sum(l["encoder_lock_s"] for l in workers) * 1000 / steps
        by_width.append(
            dict(width=n, mean_ms=mean, steps=steps, steps_per_s=median(r["steps_per_s"] for r in group))
        )
    return by_width


def profile(e, states, report, save_progress, single):
    # Profile only M528's original driver so the old concurrency symptom remains observable.
    configure(e, False)
    report["position"] = "queue profile"
    runs = []
    profile = report["profile"] = dict(runs=runs, skipped=[])
    width = 1 if single else 2

    def snapshot(result):
        profile.update(result)
        profile["costs"] = costs(result["runs"])
        save_progress()

    # A continuous trajectory reaches step 241 from different initial fields than
    # the stored restart. Compare workers only with the matching restart control.
    if report["mode"] == "full":
        controls, audit = scaling.reference(e, states)
        profile["restart_audit"] = audit
    else:
        controls = report["baseline"]["rows"]
    report["profile"].update(scaling.ladder(e, states, controls, width, 4, 2, snapshot))
    for r in profile["costs"]:
        print(
            f"×{r['width']} · mean host ms per case-step",
            {k: round(t, 3) for k, t in r["mean_ms"].items()},
        )


def compare(args, report, checkpoint, root):
    g = ProfileLane(args.software)
    try:
        report["adapter"] = g.info
        report["software"] = g.info["adapter_type"] == "CPU"
        print(g.info["device"], "·", g.info["backend_type"], "·", args.mode)
        if report["software"]:
            print("Software adapter · correctness only")
        print("Preparing G025 · warming both drivers")
        start = now()
        with ThreadPoolExecutor(4) as pool:
            base, states = prepare(g, args.library, root, pool)
            fast = variant(base)
            configure(fast, True)
            restore(g, states[1])
            warm = one(fast, 1, True)
            if g.pending_loads:
                raise RuntimeError("Incomplete load read")
            report["warmup_s"] = now() - start
            report["cells"] = int(base.sim.m.n)
            report["warmup_cycles"] = warm["pressure"]["cycles"]
            checkpoint()
            trajectory(base, "baseline", states, report, checkpoint)
            trajectory(fast, "candidate", states, report, checkpoint)
            a, b = [report[k]["summary"] for k in ("baseline", "candidate")]
            report["comparison"] = dict(
                speedup=a["seconds"] / b["seconds"],
                read_reduction=1 - b["reads"] / a["reads"],
                peak_abs=np.max([r["max_errors"] for r in report["candidate"]["rows"]], axis=0).tolist(),
            )
            print(
                f"Solver speed ratio {report['comparison']['speedup']:.3f}× · blocking reads {a['reads']} → {b['reads']}"
            )
            checkpoint()
            profile(base, states, report, checkpoint, args.single)
            report["position"] = "finished"
            report["status"] = (
                "PARTIAL" if report["profile"]["skipped"] else report["candidate"]["openfoam"]["status"]
            )
    finally:
        g.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("mode", choices=("quick", "full"), default="quick", nargs="?")
    parser.add_argument("--single", action="store_true", help="Limit the queue profile to one worker")
    parser.add_argument("--software", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    args.library = args.library.resolve()
    path = (args.out or HERE / f"Osprey-M529-compare-{args.mode}.json").resolve()
    if path.suffix != ".json":
        parser.error("Use a .json filename")
    report = dict(
        test="Osprey M5.29.4–7",
        mode=args.mode,
        status="INCOMPLETE",
        position="setup",
        single=args.single,
        host=platform.platform(),
        python=sys.version,
        numpy=np.__version__,
        wgpu=wgpu.__version__,
        blood="0.0.28",
        ram_bytes=psutil.virtual_memory().total,
    )
    t = now()

    def checkpoint():
        report["elapsed_s"] = now() - t
        save(report, path)

    print("Results", path)
    checkpoint()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            compare(args, report, checkpoint, Path(tmp))
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="HOLD", error=type(exc).__name__ + " " + str(exc))
        raise
    finally:
        checkpoint()
        print(report["status"], report["position"], "·", path)
    html = path.with_suffix(".html")
    html.write_text(render_comparison(report), encoding="utf8")
    print("Summary", html)


if __name__ == "__main__":
    main()
