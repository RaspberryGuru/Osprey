"""One reproducible G025 generation with live solver continuations."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from backend import SolverLane, bindings, control, now, unpack, HERE
from jobs import Jobs
from benchmark import save
from airframes import roster
from selection import CONDITIONS, PANEL, order, promote, score, target


def signature():
    h = hashlib.sha256()
    for name in ("M527", "M528", "M529", "M534"):
        for f in sorted((HERE.parent / name).rglob("*")):
            if f.suffix in (".py", ".wgsl", ".blood", ".sh") or f.name == "checksums":
                h.update(str(f.relative_to(HERE.parent)).encode() + f.read_bytes())
    return h.hexdigest()


def export(folder):
    dest = folder / "Osprey-M534-results.zip"
    tmp = dest.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for pattern in ["report.json", "gen-001/*.json", "gen-001/*.txt", "gen-001/c-*/*.json"]:
            for file in sorted(folder.glob(pattern)):
                z.write(file, file.relative_to(folder))
    tmp.replace(dest)


def campaign(jobs, designs, mode, update):
    if mode == "smoke":
        # Exercise an actual restart between two dissimilar geometries.
        for name in ("cross", "nose"):
            jobs.run(name, designs[name], "down", *CONDITIONS["down"], 2)
        jobs.run("cross", designs["cross"], "down", *CONDITIONS["down"], 4, True)
        update("restart smoke", {}, [], {})
        return {}
    first, second, cap = (40, 80, 120) if mode == "quick" else (120, 160, 320)
    active = list(designs)
    scores = {}
    cases = {x: {} for x in active}
    for stage, stop, keep in [
        ("screen", first, len(active) - 1),
        ("shortlist", second, 2),
        ("final", cap, 2),
    ]:
        final = stage == "final"
        scores = {}
        for pos, name in enumerate(active, 1):
            print(f"{stage} · {pos}/{len(active)} · {name}", flush=True)
            result = cases[name]
            for tag in ("up", "down", "center", "low", "high") if final else PANEL:
                result[tag] = jobs.run(name, designs[name], tag, *CONDITIONS[tag], stop, final)
            if final:
                alpha, delta, fit = target(result)
                result["trim"] = jobs.run(
                    name, designs[name], "trim", alpha, delta, stop, True
                ) | dict(fit=fit)
            scores[name] = score(result, final)
        advanced = order(scores) if final else promote(scores, designs, keep)
        update(stage, scores, advanced, {n: dict(cases[n]) for n in active})
        active = advanced
    return scores


def ranking(stage, scores, advanced):
    text = [
        f"Osprey M5.34  /  Generation 001  /  {stage}",
        "Experimental screening only. HOLD entries are unresolved.",
        "Candidate  Screen   Score   Support Reserve  Eff.   Drag N  Elevator deg  Advance",
    ]
    for name in order(scores):
        r = scores[name]
        text.append(
            f"{name:<10} {'OK' if r['screen'] else 'HOLD':<7} {r['score']:6.2f}  {r['support']:6.2f}  {r['reserve']:6.2f} {r['efficiency']:6.2f} {r['skin_drag_N']:7.3f}  {r['elevator_deg']:+7.3f}       {'yes' if name in advanced else 'no'}"
        )
    return "\n".join(text) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("library", type=Path)
    group = cli.add_mutually_exclusive_group()
    for mode in ("smoke", "quick", "full"):
        group.add_argument("--" + mode, dest="mode", action="store_const", const=mode)
    cli.set_defaults(mode="full")
    cli.add_argument(
        "--software", action="store_true", help="Permit CPU Vulkan for functional testing"
    )
    cli.add_argument("--solver", choices=("stock", "optimized", "compact"), default="optimized")
    cli.add_argument("--out", type=Path, help="Run directory. Reuse the same directory to resume.")
    args = cli.parse_args()
    start = now()
    launch = Path(os.environ.get("OSPREY534_START", "."))
    folder = (
        launch
        / (args.out or ("Osprey-M534-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")))
    ).resolve()
    gen = folder / "gen-001"
    gen.mkdir(parents=True, exist_ok=True)
    print("Run folder ·", folder, flush=True)
    out = folder / "report.json"
    g = SolverLane(args.software)
    import wgpu
    import numpy as np

    config = dict(
        mode=args.mode,
        solver=args.solver,
        source=signature(),
        device=g.info["device"],
        backend=g.info["backend_type"],
        wgpu=wgpu.__version__,
        numpy=np.__version__,
    )
    key = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    previous = json.loads(out.read_text()) if out.exists() else {}
    if previous and previous["config"] != config:
        raise ValueError("Use a new directory for changed code, GPU, mode or solver")
    if previous.get("status") in ("COMPLETE", "FUNCTIONAL_ONLY", "QUICK_ONLY"):
        export(folder)
        print("Already complete ·", folder / "Osprey-M534-results.zip")
        g.close()
        return
    resumed = bool(previous)
    data = dict(config=config, status="RUNNING", resumed=resumed, stages={}, test="Osprey M5.34")
    designs = roster()
    if args.mode == "quick":
        designs = {k: designs[k] for k in ("cross", "tip", "nose")}

    def checkpoint():
        data["session_s"] = now() - start
        save(data, out)

    def update(stage, scores, advanced, cases):
        data["stages"][stage] = dict(scores=scores, advance=advanced, conditions=cases)
        data["session_segments"] = jobs.timing
        data["connectivity_hits"] = jobs.cache.hits
        table = ranking(stage, scores, advanced)
        (gen / "ranking.txt").write_text(table)
        (gen / (stage + ".txt")).write_text(table)
        print(table, flush=True)
        checkpoint()
        export(folder)

    try:
        print(config["device"], config["backend"], args.solver, args.mode, flush=True)
        if args.mode != "full":
            print("Functional test only. No aerodynamic qualification.", flush=True)
        checkpoint()
        save(designs, gen / "parameters.json")
        with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(4) as pool:
            root = Path(d)
            unpack(root)
            lib = bindings.Library(args.library)
            data["reference"] = control(g, lib, root, pool, args.mode == "full", args.solver)
            print("G025 checks passed", flush=True)
            if args.mode == "full":
                times = data["reference"]["paired_seconds"]
                ratio = sum(times["stock"]) / sum(times["trial"])
                data["reference"]["sample_speedup"] = ratio
                print(
                    f"Matched G025 samples · {ratio:.3f}× vs stock · 320 steps {data['reference']['solver_seconds']:.1f} s",
                    flush=True,
                )
            g.release()
            checkpoint()
            begin = now()
            jobs = Jobs(g, lib, root, pool, gen, key, args.solver)
            scores = campaign(jobs, designs, args.mode, update)
            data["generation_session_s"] = now() - begin
            data["generation_wall_s"] = None if resumed else data["generation_session_s"]
            data["solver_s"] = sum(x["solver_s"] for x in jobs.timing)
            data["iterations"] = sum(x["end"] - x["start"] for x in jobs.timing)
            data["breakdown_s"] = {
                key: sum(t[key] for t in jobs.timing)
                for key in ("mesh_s", "setup_restore_s", "iteration_wall_s", "state_write_s")
            }
            data["status"] = (
                "FUNCTIONAL_ONLY"
                if args.mode == "smoke" or g.info["adapter_type"] == "CPU"
                else "QUICK_ONLY"
                if args.mode == "quick"
                else "COMPLETE"
            )
            data["eligible"] = (
                [x for x in order(scores) if scores[x]["screen"]]
                if data["status"] == "COMPLETE"
                else []
            )
            data["selection"] = "SCREEN_ONLY" if data["eligible"] else "HOLD"
            print("Selection ·", data["selection"], "· eligible", data["eligible"], flush=True)
            print(
                f"Generation session · {data['generation_session_s'] / 60:.2f} min · {data['iterations']} measured iterations"
            )
    except (Exception, KeyboardInterrupt) as ex:
        data.update(status="HOLD", error=f"{type(ex).__name__} · {ex}")
        raise
    finally:
        g.close()
        checkpoint()
        export(folder)
        print(data["status"], folder / "Osprey-M534-results.zip", flush=True)


if __name__ == "__main__":
    main()
