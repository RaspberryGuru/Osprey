"""Osprey M5.31 · portable calibration on the archived G025 case."""

import argparse
import hashlib
import json
import os
import platform
import statistics
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "M529"))
from critical import baseline, open_lane, Sampler
from benchmark import save
from lanes import np, now, bench, prepare, restore, fork, ensure_isolated, wgpu
from compare import configure, one, paired_step, CHECKS
from accelerated import variant
from scaling import capacity
import psutil
import scipy

from coordinator import Coordinator
from driver import StudyLane, pressure_detail, TUNABLE
import probes
import report531
from power531 import Power

MODES = ("smoke", "quick", "full")
EXPERIMENTS = (
    "all",
    "pressure",
    "memory",
    "locality",
    "workgroups",
    "fusion",
    "batching",
    "pace",
    "validate",
)


def fingerprint():
    h = hashlib.sha256()
    for folder in ["M527", "M528", "M529", "M531"]:
        root = HERE.parent / folder
        for path in sorted(root.rglob("*")):
            if path.name.startswith("test_"):
                continue
            if path.suffix in {".py", ".blood", ".wgsl", ".sh"} or path.name == "checksums":
                h.update(str(path.relative_to(HERE.parent)).encode())
                h.update(path.read_bytes())
    return h.hexdigest()


def hardware(g):
    keys = (
        "max-compute-workgroup-size-x",
        "max-compute-invocations-per-workgroup",
        "max-storage-buffer-binding-size",
        "max-compute-workgroups-per-dimension",
        "max-buffer-size",
    )
    mem = psutil.virtual_memory()
    return dict(
        adapter=g.info,
        host=platform.platform(),
        python=platform.python_version(),
        logical_cpus=os.cpu_count(),
        physical_cpus=psutil.cpu_count(logical=False),
        ram_bytes=mem.total,
        available_bytes=mem.available,
        limits={k: g.d.limits[k] for k in keys},
        widths=probes.sizes(g),
        numpy=np.__version__,
        scipy=scipy.__version__,
        wgpu=wgpu.__version__,
    )


def batching(base, states, refs, args, out, checkpoint):
    g = base.g
    trials = out["batching"] = []
    out["skipped_widths"] = []
    engines = [base]
    count = {"smoke": 1, "quick": 2, "full": 4}[args.mode]
    rounds = {"smoke": 1, "quick": 2, "full": 4}[args.mode]
    cap = args.max_width or (4 if args.mode == "full" else 2)
    rng = Random(531)
    try:
        for n in range(1, cap + 1):
            if n > 1:
                if not capacity(g, 1, psutil.virtual_memory().available):
                    out["skipped_widths"] = list(range(n, cap + 1))
                    print("Memory guard · stopping at", n - 1)
                    break
                engines.append(fork(base))
            ensure_isolated(engines)
        live = [variant(e) for e in engines]
        for e in live:
            configure(e, True)
        for n in range(1, len(live) + 1):
            modes = ["serial", "interleaved", "batched"] if n > 1 else ["serial"]
            for epoch in range(rounds):
                rng.shuffle(modes)
                for mode in modes:
                    row = Coordinator(g, mode).run(live[:n], states, count, refs)
                    row.update(epoch=epoch)
                    trials.append(row)
                    print(f"  {mode:12} ×{n} · {row['steps_s']:.2f} steps/s · {row['maps']} maps")
                    checkpoint()
        return live[0]
    finally:
        for e in engines[1:]:
            for stage in e.g.staging.values():
                stage.destroy()
            e.g.discard()


def integrate(base, fast, states, refs, widths, args, out, checkpoint):
    full = args.mode == "full"
    inputs = range(1, 321) if full else list(refs)
    g = fast.g
    # Reference and candidate must make live solver decisions independently.
    trace = out["trajectory"] = {}
    if full:
        controls = {}
        configure(base, False)
        restore(g, states[1])
        for i in inputs:
            controls[i] = one(base, i, i in CHECKS)
            if i % 40 == 0:
                print(f"  M5.28 control {i}/320")
        trace["control"] = bench.audit(list(controls.values()), True)
        if trace["control"]["status"] != "SCREEN_PASS":
            raise ArithmeticError("Control failed OpenFOAM")
        checkpoint()
    else:
        controls = refs
    configure(fast, True)
    g.tune(widths)
    rows = []
    errors = []
    for i in inputs:
        if i == 1 or (not full and i == 241):
            restore(g, states[i])
        row = one(fast, i, i in CHECKS if full else i in (1, 4, 241, 244))
        errors.append(paired_step(row, controls[i]))
        rows.append(row)
        if full and i % 40 == 0:
            trace["completed"] = i
            print(f"  Candidate {i}/320")
            checkpoint()
    audit = bench.audit(rows, full)
    trace.update(
        candidate=audit,
        peak_abs=np.max(errors, axis=0).tolist(),
        count=len(rows),
        control_seconds=sum(r["wall"] for r in controls.values()),
        candidate_seconds=sum(r["wall"] for r in rows),
        loads=[
            dict(
                step=r["step"],
                loads=r["loads"][:4],
                cycles=r["pressure"]["cycles"],
                residual=r["pressure"]["final"],
                ms=r["wall"] * 1000,
            )
            for r in rows
        ],
    )
    if audit["status"] == "HOLD":
        raise ArithmeticError("Candidate failed OpenFOAM")
    print(" ", audit["status"], "· max matched error", max(trace["peak_abs"]))
    checkpoint()
    # Equal workload, same driver, no instrumentation or state uploads inside timing.
    pairs = out["pairs"] = []
    rounds = {"full": 6, "quick": 2, "smoke": 1}[args.mode]
    for j in range(rounds):
        pair = {}
        for key in ["default", "tuned"] if j % 2 == 0 else ["tuned", "default"]:
            g.tune(widths if key == "tuned" else {})
            seconds = 0
            for first in [1, 241]:
                restore(g, states[first])
                g.q.on_submitted_work_done_sync()
                for i in range(first, first + (1 if args.mode == "smoke" else 4)):
                    row = one(fast, i, False)
                    paired_step(row, refs[i])
                    seconds += row["wall"]
            pair[key] = seconds * 1000 / (2 if args.mode == "smoke" else 8)
        pairs.append(pair)
        print(f"  Pair {j + 1}/{rounds} · default {pair['default']:.2f} → tuned {pair['tuned']:.2f} ms")
        checkpoint()
    ratios = [p["default"] / p["tuned"] for p in pairs]
    result = out["profile"]
    result.update(
        speedup=statistics.median(ratios),
        wins=sum(v > 1 for v in ratios),
        validated=full and not out["software"],
    )
    result["use_tuned"] = bool(result["validated"] and result["speedup"] >= 1.05 and result["wins"] >= 5)
    result["recommended_widths"] = widths if result["use_tuned"] else {k: 128 for k in TUNABLE}


def check_widths(profile, source, allowed):
    if profile.get("source") != source or not profile.get("validated"):
        raise ValueError("Use a full hardware profile from this benchmark revision")
    widths = profile["tested_widths"]
    if set(widths) != set(TUNABLE) or not all(type(w) is int and w in allowed for w in widths.values()):
        raise ValueError("Incompatible workgroup sizes")
    return widths


def run(args, out, folder, origin, checkpoint):
    def selected(name):
        return args.experiment in ("all", name)

    def phase(label):
        out["phase"] = label
        out.setdefault("timeline", []).append(dict(name=label, start_ms=1000 * (now() - origin)))
        print(f"\n{label} · {now() - origin:.1f} s")
        checkpoint()

    g, ts = open_lane(args.software, args.host_only, StudyLane)
    try:
        out.update(hardware=hardware(g), timestamps=ts, software=g.info["adapter_type"] == "CPU")
        print(g.info["device"], g.info["backend_type"], ts)
        if out["software"]:
            print("Software device · functional checks only")
        widths = {k: 128 for k in TUNABLE}
        if args.profile:
            previous = json.loads(args.profile.read_text())
            out["imported_from"] = (
                previous.get("profile", previous).get("hardware", {}).get("adapter", {}).get("device")
            )
            widths = check_widths(previous.get("profile", previous), out["source"], probes.sizes(g))
        rounds, repeat = {"full": (11, 12), "quick": (5, 4), "smoke": (1, 1)}[args.mode]
        if selected("memory"):
            phase("Memory and compute")
            out["memory"] = probes.memory(g, rounds, repeat, args.mode)
        if args.experiment == "memory":
            return
        phase("G025 · FP32 control and Blood / FP64 OpenFOAM checks")
        with ThreadPoolExecutor(4) as pool:
            base, states = prepare(g, args.library, folder, pool)
            refs, out["control"] = baseline(base, states)
            out["mesh"] = dict(
                cells=int(base.sim.m.n), shared_bytes=g.shared_bytes, private_bytes=g.private_bytes
            )
            print(" ", out["control"]["status"], out["mesh"])
            if selected("batching"):
                phase("Coordinated independent solves")
                fast = batching(base, states, refs, args, out, checkpoint)
            else:
                fast = variant(base)
                configure(fast, True)
            if selected("pace"):
                phase("Fixed work · randomized idle intervals")
                out["pace"] = probes.pace(fast, states, refs, args.mode, origin)
            if selected("pressure") or selected("workgroups") or selected("locality") or selected("fusion"):
                # The same matrix and complete solved fields for every isolated experiment.
                restore(g, states[241])
                paired_step(one(fast, 241, False), refs[241])
            if selected("pressure"):
                phase("Pressure kernels and grid levels")
                out["pressure"] = pressure_detail(fast, states[241], refs)
                out["dot"] = probes.reduction(g, rounds, repeat)
            if selected("workgroups") and not args.profile:
                phase("Workgroup search")
                widths, out["tuning"] = probes.tune(g, rounds, repeat)
            if selected("fusion"):
                phase("Fused pressure residual")
                out["fusion"] = probes.fusion(g, rounds, repeat)
            if selected("locality"):
                phase("Pressure matrix ordering")
                out["locality"] = probes.locality(g, rounds, repeat)
                out["coarse_orderings"] = [probes.locality(g, rounds, repeat, j) for j in (1, 3)]
            if selected("validate"):
                phase("Integrated validation and paired timings")
                out["profile"] = dict(
                    source=out["source"],
                    hardware=out["hardware"],
                    tested_widths=widths,
                    imported=bool(args.profile),
                    validated=False,
                )
                integrate(base, fast, states, refs, widths, args, out, checkpoint)
    finally:
        g.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("library", type=Path)
    mode = cli.add_mutually_exclusive_group()
    for name in MODES:
        mode.add_argument("--" + name, action="store_const", const=name, dest="mode")
    cli.set_defaults(mode="quick")
    cli.add_argument("--experiment", choices=EXPERIMENTS, default="all")
    cli.add_argument("--profile", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--max-width", type=int, choices=range(1, 5))
    for opt in ("software", "host-only", "no-sensors"):
        cli.add_argument("--" + opt, action="store_true")
    cli.add_argument(
        "--power", action="store_true", help="Opt in to preauthorized macOS powermetrics sampling"
    )
    args = cli.parse_args()
    args.library = args.library.resolve()
    os.chdir(os.environ.get("OSPREY531_DIR", HERE))
    if args.profile and args.experiment not in ("validate", "all"):
        cli.error("Use --profile with validation")
    suffix = "" if args.experiment == "all" else "-" + args.experiment
    if args.profile:
        suffix += "-transfer"
    dest = Path(os.environ.get("OSPREY531_DIR", HERE))
    path = (args.out or dest / f"Osprey-M531-{args.mode}{suffix}.json").resolve()
    if path.suffix != ".json" or (
        args.profile and args.profile.resolve() in (path, path.with_suffix(".profile.json"))
    ):
        cli.error("Choose a separate JSON output path")
    origin = now()
    data = dict(
        test="Osprey M5.31",
        source=fingerprint(),
        mode=args.mode,
        experiment=args.experiment,
        status="INCOMPLETE",
    )

    def checkpoint():
        data["elapsed_s"] = now() - origin
        save(data, path)

    print("Report ·", path)
    checkpoint()
    power = Power(origin, args.power)
    sample = Sampler(origin, not args.no_sensors)
    try:
        with tempfile.TemporaryDirectory() as folder, sample, power:
            run(args, data, Path(folder), origin, checkpoint)
        data.update(status="FUNCTIONAL_ONLY" if data["software"] else "COMPLETE", phase="Done")
        data["elapsed_s"] = now() - origin
        data["sensors"] = sample.report()
        data["power"] = power.report()
        path.with_suffix(".html").write_text(report531.render([data]), encoding="utf8")
        if "profile" in data:
            save(data["profile"], path.with_suffix(".profile.json"))
    except (Exception, KeyboardInterrupt) as exc:
        data.update(status="HOLD", error=type(exc).__name__ + " " + str(exc))
        raise
    finally:
        data["sensors"] = sample.report()
        data["power"] = power.report()
        checkpoint()
        print(data["status"], path)


if __name__ == "__main__":
    main()
