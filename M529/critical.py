"""M5.30 focused diagnostic. One Metal queue, real fields, no solver changes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import platform
import tempfile
from threading import Barrier
import psutil

from benchmark import save
from lanes import HERE, bench, now, prepare, restore, wgpu, fork, ensure_isolated
from accelerated import variant
from compare import configure, one, paired_step
from trace_queue import open_lane, overlap_ms
from scaling import capacity
from trace_summary import summarize, html
from sensors import Sampler


def run_steps(e, first, count, barrier, midpoint=None):
    g = e.g
    rows = []
    barrier.wait(timeout=60)
    begin = now()
    pause = 0.0
    for i in range(first, first + count):
        g.step_id = i
        start = now()
        row = e.step()
        row.update(
            step=i,
            start_ms=(start - g.origin) * 1000,
            guarded={k: v["guarded_components"] for k, v in row.pop("sgs").items()},
        )
        rows.append(row)
        if midpoint and i == first + count // 2 - 1:
            t = now()
            midpoint()
            pause = now() - t
    return begin, now(), rows, pause


def trial(engines, state, ref, first, count, clock, origin, midpoint=None):
    q = engines[0].g.q
    try:
        for e in engines:
            restore(e.g, state)
            e.g.start_trace(origin, clock)
        q.on_submitted_work_done_sync()
        gate = Barrier(len(engines))
        with ThreadPoolExecutor(len(engines)) as pool:
            futures = [pool.submit(run_steps, e, first, count, gate, midpoint) for e in engines]
            results = [f.result() for f in futures]
        wall = max(x[1] for x in results) - min(x[0] for x in results)
        q.on_submitted_work_done_sync()
        lanes = []
        for e, (t, end, rows, pause) in zip(engines, results):
            data = e.g.finish_trace(wall)
            data.update(start_ms=(t - origin) * 1000, span_s=end - t, steps=[], save_ms=1000 * pause)
            events = data["events"]
            passes = [x for x in events if x["call"] == "submit"]
            if len(passes) != e.g.submits:
                raise RuntimeError("Incomplete submission log")
            for row in rows:
                i = row["step"]
                diff = paired_step(row, ref[i])
                group = [x for x in passes if x["step"] == i]
                if not group:
                    raise ValueError("Missing compute trace")
                gpu = None
                if all("gpu_ms" in x for x in group):
                    gpu = {}
                    for x in group:
                        gpu[x["stage"]] = gpu.get(x["stage"], 0) + x["gpu_ms"]
                data["steps"].append(
                    dict(
                        step=i,
                        start_ms=row["start_ms"],
                        wall_ms=row["wall"] * 1000,
                        phase_ms={k: v * 1000 for k, v in row["stages_s"].items()},
                        cycles=row["pressure"]["cycles"],
                        submissions=len(group),
                        dispatches=sum(x["dispatches"] for x in group),
                        peak_abs=diff,
                        gpu_ms=gpu,
                    )
                )
            lanes.append(data)
        if len(lanes) == 2:
            for i, l in enumerate(lanes):
                l["submit_during_peer_read_ms"] = overlap_ms(l["events"], lanes[1 - i]["events"])
        return dict(
            width=len(lanes),
            wall_s=wall,
            timestamps_requested=clock,
            lanes=lanes,
            checkpoint=midpoint is not None,
            steps_s=count * len(engines) / wall,
        )
    finally:
        for e in engines:
            e.g.drop_timer()
            e.g.events = None


def baseline(e, states):
    controls = {}
    for i, state in states.items():
        restore(e.g, state)
        for j in range(i, i + 4):
            controls[j] = one(e, j, j in (i, i + 3))
    audit = bench.audit(list(controls.values()), False)
    if audit["status"] != "SAMPLE_OK":
        raise ArithmeticError("G025 reference check failed")
    return controls, audit


def late_window(e, initial):
    # Recreate the live state just before 161. Save only the persistent fields.
    restore(e.g, initial)
    rows = {}
    for i in range(1, 201):
        rows[i] = one(e, i, i in (1, 4, 80, 160))
        if i == 160:
            state = {k: e.g.read(k) for k in initial}
        if i % 20 == 0:
            print(f"  M5.28 reference · {i}/200")
    if not all(r["pressure"]["converged"] for r in rows.values()):
        raise ArithmeticError("Reference pressure")
    return state, rows


def run(args, out, root, origin, checkpoint):
    g, ts = open_lane(args.software, args.host_only)
    clock = g.period is not None
    out.update(adapter=g.info, timestamp_info=ts, queue=[], window=[], warnings=[])
    print(g.info["device"], g.info["backend_type"], "· timestamps", ts)
    if g.info["adapter_type"] == "CPU":
        print("Software adapter · functional checks only")
    try:
        with ThreadPoolExecutor(4) as pool:
            base, states = prepare(g, args.library, root, pool)
            ctrl, out["audit"] = baseline(base, states)
            print("G025 · OpenFOAM and Blood sample checks passed")
            checkpoint()
            # One and two worker tests use the same M5.28 work, without a progress save.
            extra = None
            if not args.single and capacity(g, 1, psutil.virtual_memory().available):
                extra = fork(base)
            elif not args.single:
                out["warnings"].append("Two-case test skipped by memory guard")
            engines = [base, extra] if extra else [base]
            ensure_isolated(engines)
            try:
                widths = [1, 2] if extra else [1]
                order = [(n, False) for n in widths]
                if clock:
                    order += [(n, True) for n in widths[::-1]]
                if args.mode == "full":
                    order += order[::-1]
                for n, gpu in order:
                    count = 1 if args.mode == "smoke" else 4
                    result = trial(engines[:n], states[241], ctrl, 241, count, gpu, origin)
                    out["queue"].append(result)
                    print(
                        f"  M5.28 ×{n} · {'timed GPU passes' if gpu else 'host timers'} · {result['steps_s']:.2f} steps/s"
                    )
                    checkpoint()
            finally:
                if extra:
                    extra.g.discard()
            if args.mode == "full":
                state, ref = late_window(base, states[1])
                first, count = 161, 40
            else:
                first, count = 241, (2 if args.mode == "smoke" else 4)
                state, ref = states[first], ctrl
            cut = first + count // 2 - 1
            out.update(first=first, count=count, cut=cut)
            payload = {
                "baseline": {"rows": [r for i, r in ref.items() if i <= cut]},
                "candidate": {"rows": [r for i, r in ref.items() if i <= cut]},
            }

            def midpoint():
                # Serialize a fixed-size representative progress file off the solver timer.
                save(payload, root / "progress.json")

            fast = variant(base)
            configure(fast, True)
            restore(g, state)
            paired_step(one(fast, first, False), ref[first])
            checkpoint()
            plan = [(clock, False), (clock, True)]
            if args.mode != "smoke":
                plan += plan[::-1]
            if args.mode == "full" and clock:
                plan += [(False, True), (False, False)]
            for j, (gpu, write) in enumerate(plan):
                result = trial(
                    [fast], state, ref, first, count, gpu, origin, midpoint if write else None
                )
                out["window"].append(result)
                print(
                    f"  M5.29.7 {first}–{first + count - 1} · {j + 1}/{len(plan)} · save {write} · {result['wall_s']:.2f} s · matched"
                )
                checkpoint()
            out["save_bytes"] = (root / "progress.json").stat().st_size
            for block in out["queue"] + out["window"]:
                for lane in block["lanes"]:
                    if lane["warning"]:
                        out["warnings"].append(lane["warning"])
            out["summary"] = summarize(out)
            out["status"] = "PROFILE_OK" if not out["warnings"] else "PARTIAL"
    finally:
        g.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("library", type=Path)
    cli.add_argument("mode", choices=["smoke", "quick", "full"], default="quick", nargs="?")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--host-only", action="store_true")
    cli.add_argument("--single", action="store_true")
    cli.add_argument("--software", action="store_true")
    cli.add_argument("--sensors", action="store_true")
    args = cli.parse_args()
    args.library = args.library.resolve()
    path = (args.out or HERE / f"Osprey-M530-profile-{args.mode}.json").resolve()
    if path.suffix != ".json":
        cli.error("Use a .json filename")
    origin = now()
    data = dict(
        test="Osprey M5.30 critical sections",
        mode=args.mode,
        host=platform.platform(),
        wgpu=wgpu.__version__,
        single=args.single,
        status="INCOMPLETE",
    )

    def checkpoint():
        data["elapsed_s"] = now() - origin
        save(data, path)

    print("Profile ·", path)
    checkpoint()
    try:
        with tempfile.TemporaryDirectory() as folder, Sampler(origin, args.sensors) as sample:
            run(args, data, Path(folder), origin, checkpoint)
    except (Exception, KeyboardInterrupt) as exc:
        data.update(status="HOLD", error=type(exc).__name__ + " " + str(exc))
        raise
    finally:
        if "sample" in locals():
            data["sensors"] = sample.report()
        checkpoint()
        print(data["status"], path)
    path.with_suffix(".html").write_text(html(data), encoding="utf8")
    print("Offline report", path.with_suffix(".html"))


if __name__ == "__main__":
    main()
