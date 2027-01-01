"""M5.33 final matched replay and staged generation budget."""

import argparse
import ctypes
import hashlib
import os
import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from pathlib import Path

import builder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "M532"))
import study532 as prev
from accelerated import DevicePressure, variant
from benchmark import save
from compare import configure, one, paired_step
from driver import StudyLane, pressure_detail
from freeze import freeze, identity
from lanes import now, prepare, restore
from pcg import PressurePlan
from pressure import Pressure
from trace_queue import open_lane


def second_plan(e, pool):
    # Share the physical fields. Only one pressure plan is active at a time.
    sim, g = e.sim, e.g
    m = sim.m
    cpu = Pressure(sim.lib, m.owner, m.neighbour, m.n)
    graph = freeze(cpu)
    alt = copy(e)
    p = alt.pcg = DevicePressure.__new__(DevicePressure)
    p.__dict__.update(PressurePlan(g, cpu, pool).__dict__)
    p.initial_op = g.kernel("pressure_gate", 1, p.err, p.norm, "pcg_gate")
    p.update_op = g.kernel("pressure_gate", 1, p.summary, p.norm, "pcg_gate")
    return alt, graph


def select(e):
    e.g.label(e)
    e.g.tags.update(pcg_gate="pressure", sgs_gate="transport")
    configure(e, True)


def replay(e, state, refs, count, paced=False):
    select(e)
    restore(e.g, state)
    e.g.q.on_submitted_work_done_sync()
    start = now()
    delay = 0
    cycles = 0
    prior = []
    for i in range(241, 241 + count):
        row = one(e, i, False)
        paired_step(row, refs[i])
        cycles += row["pressure"]["cycles"]
        prior.append(row["wall"])
        # Yield after an unusually slow step. Account for every yield.
        if (
            paced
            and len(prior) >= 3
            and i < 240 + count
            and prior[-1] > 1.15 * statistics.median(prior[:-1])
        ):
            begin = now()
            time.sleep(min(0.004, 0.04 * prior[-1]))
            delay += now() - begin
    e.g.q.on_submitted_work_done_sync()
    return dict(ms=1000 * (now() - start) / count, yield_ms=delay * 1000, cycles=cycles)


def experiment(args, out, folder, checkpoint, origin):
    full = args.mode == "full"
    count = {"full": 10, "quick": 4, "smoke": 1}[args.mode]
    steps = {"full": 320, "quick": 8, "smoke": 1}[args.mode]
    g, ts = open_lane(args.software, False, StudyLane)

    def stage(title):
        out["phase"] = title
        out["timeline_s"].append([now() - origin, title])
        print(title, flush=True)
        checkpoint()

    try:
        out.update(
            hardware=prev.old.hardware(g),
            timestamps=ts,
            software=g.info["adapter_type"] == "CPU",
            plans={},
            blocks=[],
        )
        print(g.info["device"], g.info["backend_type"])
        with ThreadPoolExecutor(4) as pool:
            stage("Prepare G025 and both pressure graphs")
            base, states = prepare(g, args.lib, folder, pool)
            native = variant(base)
            frozen, graph = second_plan(native, pool)
            engines = {"native": native, "frozen": frozen}
            refs = {}
            for name, e in engines.items():
                stage(name + " · check against archived forces")
                select(e)
                info = out["plans"][name] = dict(graph=identity(e.pcg.cpu.levels))
                refs[name], info["control"] = prev.old.baseline(e, states)
                if count > 4:
                    restore(g, states[241])
                    for i in range(241, 241 + count):
                        refs[name][i] = one(e, i, False)
                info["pressure"] = pressure_detail(e, states[241], refs[name])

            def pair(load, order, copies=0):
                stage(load + " · " + " / ".join(order))
                with prev.copies(copies):
                    for name in order:
                        trial = replay(engines[name], states[241], refs[name], count)
                        out["blocks"].append(dict(load=load, plan=name, **trial))

            order = list(engines)
            pair("before", order)
            if full:
                pair("before", order[::-1])
            for name, e in engines.items():
                stage(name + " · continuous solver replay")
                select(e)
                _, result = prev.trajectory(e, states[1], None, steps, name)
                out["plans"][name]["trajectory"] = result
            pair("after", order[::-1])
            if full:
                pair("after", order)
                stage("Optional normal use window · no application activity recorded")
                for j in range(4):
                    pair("uncontrolled", order[:: (-1 if j % 2 else 1)])
                out["pacing"] = []
                stage("CPU copy stress · paired pacing with delay included")
                with prev.copies(1):
                    for j in range(4):
                        trial = {}
                        for key in ["regular", "yield"][:: (-1 if j % 2 else 1)]:
                            trial[key] = replay(
                                frozen, states[241], refs["frozen"], count, key == "yield"
                            )
                        out["pacing"].append(trial)
                        checkpoint()
            stage("Replay archived generations and estimate solver time")
            curves = {
                k: v["trajectory"]["ms"]
                for k, v in out["plans"].items()
                if full
                and not out["software"]
                and v["trajectory"]["audit"]["status"] == "SCREEN_PASS"
            }
            out["builder"] = builder.study(curves)
            out["profile"] = dict(
                source=out["source"],
                same_graph=out["plans"]["native"]["graph"] == graph,
                advisory_only=True,
                automatic_pruning=False,
                solver_seconds={k: sum(v) / 1000 for k, v in curves.items()},
                generation=out["builder"]["projection"],
            )
            print(out["profile"])
    finally:
        g.close()


def fingerprint():
    h = hashlib.sha256(prev.old.fingerprint().encode())
    for directory in (HERE.parent / "M532", HERE):
        for f in sorted(directory.iterdir()):
            if f.suffix in (".py", ".wgsl", ".sh", ".csv", ".sha256", ".npz"):
                h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lib", type=Path)
    mode = cli.add_mutually_exclusive_group()
    for name in ["smoke", "quick", "full"]:
        mode.add_argument("--" + name, dest="mode", action="store_const", const=name)
    cli.set_defaults(mode="full")
    cli.add_argument("--software", action="store_true")
    cli.add_argument("--power", action="store_true")
    cli.add_argument("--out", type=Path, default=Path("Osprey-M533.json"))
    args = cli.parse_args()
    args.lib = args.lib.resolve()
    path = (Path(os.environ.get("OSPREY533_START", ".")) / args.out).resolve()
    if path.suffix != ".json":
        cli.error("Expected --out file.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    out = dict(
        test="Osprey M5.33",
        mode=args.mode,
        status="RUNNING",
        source=fingerprint(),
        timeline_s=[],
        nice=os.getpriority(os.PRIO_PROCESS, 0),
        queue_priority="not exposed",
    )
    if sys.platform == "darwin":
        qos = getattr(ctypes.CDLL(None), "qos_class_self", None)
        out["qos"] = qos() if qos else None
    origin = now()
    power = prev.old.Power(origin, args.power)
    sample = prev.old.Sampler(origin, True)

    def checkpoint():
        out["seconds"] = now() - origin
        save(out, path)

    try:
        with tempfile.TemporaryDirectory() as folder, sample, power:
            experiment(args, out, Path(folder), checkpoint, origin)
        save(out["profile"], path.with_suffix(".profile.json"))
        out["status"] = (
            "FUNCTIONAL_ONLY"
            if out["software"]
            else ("COMPLETE" if args.mode == "full" else "SAMPLE_ONLY")
        )
        out["phase"] = "Done"
    except (Exception, KeyboardInterrupt) as ex:
        out.update(status="HOLD", error=type(ex).__name__ + " " + str(ex))
        raise
    finally:
        out.update(sensors=sample.report(), power=power.report())
        checkpoint()
        print(out["status"], path)


if __name__ == "__main__":
    main()
