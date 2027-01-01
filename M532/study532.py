"""M5.32 matched Apple Silicon calibration on G025."""

import argparse
import hashlib
import os
import statistics
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Event

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "M531"))
import psutil
import study as old
from accelerated import variant
from benchmark import save
from compare import CHECKS, configure, one, paired_step
from coordinator import Coordinator
from driver import StudyLane, pressure_detail
from freeze import freeze
from lanes import (
    BASE,
    bench,
    bindings,
    engine,
    ensure_isolated,
    fork,
    now,
    np,
    restore,
    snapshot,
    solve,
)
from operators import fixed_probe, spatial
from scaling import capacity
from trace_queue import open_lane


def prepare(g, lib, folder, pool, out):
    cwd = Path.cwd()
    try:
        os.chdir(BASE)
        bench.unpack(folder)
        sim = solve.Simple(bindings.Library(lib), folder)
        out["hierarchy"] = freeze(sim.coupled)
        print("Frozen grid sizes", out["hierarchy"]["sizes"])
        e = engine.Engine(g, sim, pool)
        e.wall.result()
        states = {1: snapshot(sim, e.fields)}
        if not e.step(True)["pressure"]["converged"]:
            raise ArithmeticError("Warmup failed")
        g.label(e)
        bench.restart(sim)
        states[241] = snapshot(sim, e.fields)
        return e, states
    finally:
        os.chdir(cwd)


def run_batches(base, states, ref, out, count, reps, limit, save_now):
    # Copy lanes before installing gated kernels. Coarse factors stay private.
    lanes = [base]
    results = out["batches"] = []
    try:
        while len(lanes) < limit and capacity(base.g, 1, psutil.virtual_memory().available):
            lanes.append(fork(base))
        ensure_isolated(lanes)
        out["memory_limited"] = len(lanes) < limit
        live = [variant(lane) for lane in lanes]
        for lane in live:
            configure(lane, True)
        for width in (2, 4):
            if width > len(live):
                continue
            for epoch in range(reps):
                modes = ["serial", "batched"]
                if epoch % 2:
                    modes.reverse()
                for mode in modes:
                    result = Coordinator(base.g, mode).run(live[:width], states, count, ref)
                    result["epoch"] = epoch
                    results.append(result)
                    print(
                        f"  {mode} ×{width} · {result['steps_s']:.2f} steps/s · {result['maps']} maps"
                    )
                    save_now()
        # Independently confirm a provisional width with twice as many steps.
        if reps >= 4:
            from policy import evidence

            candidates = []
            for width in (2, 4):
                matches = [r for r in results if r["width"] == width]
                if not matches:
                    continue
                speeds = {(r["epoch"], r["mode"]): r["steps_s"] for r in matches}
                test = evidence([speeds[j, "batched"] / speeds[j, "serial"] for j in range(reps)])
                if test["qualifies"]:
                    candidates.append((test["median_speedup"], width))
            if candidates:
                width = max(candidates)[1]
                out["holdout"] = {}
                for mode in ("batched", "serial"):
                    check = Coordinator(base.g, mode).run(live[:width], states, count * 2, ref)
                    out["holdout"][mode] = check
                    print(f"  Confirmation {mode} ×{width} · {check['steps_s']:.2f} steps/s")
                    save_now()
        return live[0]
    finally:
        for e in lanes[1:]:
            for b in e.g.staging.values():
                b.destroy()
            e.g.discard()


@contextmanager
def copies(workers):
    stop = Event()

    def work(ready):
        a = np.ones(8 * 1024**2, dtype=np.float32)
        b = np.empty_like(a)
        n = 0
        while not stop.is_set():
            np.copyto(b, a)
            n += 1
            if n == 1:
                ready.set()
        return n

    with ThreadPoolExecutor(max(1, workers)) as pool:
        events = [Event() for _ in range(workers)]
        jobs = [pool.submit(work, ev) for ev in events]
        try:
            if not all(ev.wait(10) for ev in events):
                raise RuntimeError("Contention worker failed")
            yield
        finally:
            stop.set()
            for job in jobs:
                job.result()


def window(e, states, ref, count, starts=(1, 241)):
    rows = []
    for first in starts:
        restore(e.g, states[first])
        e.g.q.on_submitted_work_done_sync()
        for i in range(first, first + count):
            row = one(e, i, False)
            paired_step(row, ref[i])
            rows.append(row)
    return 1000 * statistics.mean(r["wall"] for r in rows)


def trajectory(e, state, ref, steps, label):
    restore(e.g, state)
    e.g.q.on_submitted_work_done_sync()
    errors = []
    rows = {}
    for i in range(1, steps + 1):
        rows[i] = one(e, i, i in CHECKS)
        if ref:
            errors.append(paired_step(rows[i], ref[i]))
        if i % 40 == 0:
            print(f"  {label} · {i}/{steps}")
    total = sum(row["wall"] for row in rows.values())
    audit = bench.audit(list(rows.values()), True) if steps == 320 else {"status": "SAMPLE_ONLY"}
    if audit["status"] == "HOLD":
        raise ArithmeticError(str(audit))
    return rows, dict(
        audit=audit,
        seconds=total,
        steps=steps,
        peak_abs=np.max(errors, axis=0).tolist() if errors else [],
        ms=[r["wall"] * 1000 for r in rows.values()],
        cycles=[r["pressure"]["cycles"] for r in rows.values()],
        stage_seconds={
            k: sum(r["stages_s"][k] for r in rows.values()) for k in rows[1]["stages_s"]
        },
        read_seconds=sum(r["read_s"] for r in rows.values()),
        loads=[r["loads"][:3] for r in rows.values()],
    )


def run(args, out, folder, checkpoint):
    def stage(name):
        out["phase"] = name
        checkpoint()
        print(f"\n{name} · {out['seconds']:.1f} s")

    count, reps, steps, limit = {
        "smoke": (1, 1, 1, 2),
        "quick": (6, 2, 8, 2),
        "full": (16, 4, 320, 4),
    }[args.mode]
    g, ts = open_lane(args.software, False, StudyLane)
    try:
        out.update(
            hardware=old.hardware(g), timestamps=ts, software=g.info["adapter_type"] == "CPU"
        )
        print(g.info["device"], g.info["backend_type"])
        with ThreadPoolExecutor(4) as pool:
            stage("Frozen graph and OpenFOAM control")
            base, states = prepare(g, args.lib, folder, pool, out)
            refs, out["control"] = old.baseline(base, states)
            for first in states:
                if count > 4:
                    restore(g, states[first])
                    for i in range(first, first + (count * 2 if reps >= 4 else count)):
                        refs[i] = one(base, i, False)
            stage("Paired batching")
            fast = run_batches(base, states, refs, out, count, reps, limit, checkpoint)
            stage("Fixed operators and live pressure profile")
            out["fixed"] = fixed_probe(fast, reps + 1)
            out["pressure"] = pressure_detail(fast, states[241], refs)
            stage("Integrated Morton ordering")
            alt, out["layout"] = spatial(fast)
            # Warm the new pipeline outside all timing pairs.
            window(alt, states, refs, 1, (241,))
            out["ordering"] = []
            for j in range(reps):
                pair = {}
                for key, e in [("original", fast), ("morton", alt)][:: (-1 if j % 2 else 1)]:
                    pair[key] = window(e, states, refs, min(6, count))
                out["ordering"].append(pair)
                print("  ms/step", pair)
                checkpoint()
            stage("Concurrent CPU copies during solver replay")
            out["contention"] = []
            for j in range(3 if args.mode == "full" else 1):
                times = {}
                for n in [(0, 1, 2), (1, 2, 0), (2, 0, 1)][j]:
                    with copies(n):
                        times[str(n)] = window(fast, states, refs, min(count, 6), (241,))
                print("  ms/step", times)
                out["contention"].append(times)
                checkpoint()
            stage("Natural order trajectory")
            rows, out["original"] = trajectory(fast, states[1], None, steps, "original")
            stage("Morton trajectory")
            _, out["morton"] = trajectory(alt, states[1], rows, steps, "Morton")
            stage("Historical ranking and policy")
            import policy
            import rank532

            out["ranking"] = rank532.evaluate()
            out["profile"] = policy.select(out)
    finally:
        g.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lib", type=Path)
    mode = cli.add_mutually_exclusive_group()
    for name in ["smoke", "quick", "full"]:
        mode.add_argument("--" + name, dest="mode", action="store_const", const=name)
    cli.set_defaults(mode="full")
    cli.add_argument("--software", action="store_true")
    cli.add_argument("--out", type=Path, default=Path("Osprey-M532.json"))
    args = cli.parse_args()
    args.lib = args.lib.resolve()
    path = (Path(os.environ.get("OSPREY532_START", ".")) / args.out).resolve()
    if path.suffix != ".json":
        cli.error("Expected --out file.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(old.fingerprint().encode())
    for f in sorted(HERE.iterdir()):
        if f.suffix in (".py", ".wgsl", ".sh", ".csv", ".sha256", ".npz"):
            h.update(f.name.encode() + f.read_bytes())
    out = dict(test="Osprey M5.32", mode=args.mode, status="RUNNING", source=h.hexdigest())
    t = now()

    def checkpoint():
        out["seconds"] = now() - t
        save(out, path)

    try:
        with tempfile.TemporaryDirectory() as folder:
            run(args, out, Path(folder), checkpoint)
        save(out["profile"], path.with_suffix(".profile.json"))
        out.update(status="FUNCTIONAL_ONLY" if out["software"] else "COMPLETE", phase="Done")
    except (Exception, KeyboardInterrupt) as ex:
        out.update(status="HOLD", error=type(ex).__name__ + " " + str(ex))
        raise
    finally:
        checkpoint()
        print(out["status"], path)


if __name__ == "__main__":
    main()
