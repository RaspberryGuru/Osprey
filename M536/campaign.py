"""M5.36 • full exploratory powered cruise campaign on one native WebGPU lane."""

import json
from timing import Clock
from collections import Counter
import argparse, os, sys, hashlib, fcntl, tempfile, time, shutil, zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from runtime536 import (
    HERE,
    Trials,
    SolverLane,
    read,
    write,
    build,
    control,
    unpack,
    bindings,
    THRUST,
    mesh517,
)
from generation import signature
import wgpu, numpy as np
import evolution as ev, ranking as rank, visuals


def source():
    h = hashlib.sha256(signature().encode())
    for p in sorted(HERE.rglob("*")):
        if (
            p.is_file()
            and not {"__pycache__", ".DS_Store", ".ruff_cache"}.intersection(p.parts)
            and not p.name.startswith(".")
        ):
            if (
                p.suffix in (".py", ".js", ".json", ".npz", ".cpp", ".inc", ".sh", "")
                or "base" in p.parts
            ):
                h.update(str(p.relative_to(HERE)).encode() + p.read_bytes())
    return h.hexdigest()


def once(path, compute):
    if path.exists():
        return read(path)
    result = compute()
    write(path, result)
    return result


def evaluate(job, row, stage, smoke=False):
    final = stage in ("final", "refine")
    cap = (
        4
        if smoke and final
        else 2
        if smoke
        else dict(screen=120, shortlist=160, final=320, refine=320)[stage]
    )
    cases = {}
    job.stage = stage
    for tag, (alpha, delta) in {**rank.PANEL, **(rank.EXTRA if final else {})}.items():
        cases[tag] = job.case(
            tag, alpha, delta, THRUST, cap, final, visuals.capture if tag == "center" else None
        )
    if final:
        lever = (row["p"]["pivotZ"] - job.report["cg_mm"][2]) * 0.001
        for tag, prev in [("trim", "center"), ("corrected", "trim")]:
            params = rank.change(cases, cases[prev], lever) if not smoke else (1.0, 1.0, 4.4)
            if (
                tag == "corrected"
                and max(abs(np.array(cases[prev]["balance"])) / [0.12, 0.07, 0.005]) <= 1
            ):
                break
            cases[tag] = job.case(tag, *params, cap, True, visuals.capture)
            if smoke:
                break
    result = rank.grade(row, cases, job.report, final)
    return result | dict(stage=stage, steps={k: x["steps"] for k, x in cases.items()})


def order(x):
    return not x["eligible"], not x["final"], -x["score"]


def table(g, rows):
    head = [
        f"Osprey M5.36  /  {g:03d}  /  15 m/s  /  estimates only",
        "Rank only eligible finals. Early scores have different fidelity.",
        "ID             stage     score   support  reserve  efficiency  drag N    pack W    alpha   delta  status",
    ]
    for x in sorted(rows, key=order):
        head.append(
            f"{x['id']:14s} {x['stage']:9s} "
            + " ".join(
                f"{x[k]:8.3f}"
                for k in (
                    "score",
                    "support",
                    "reserve",
                    "efficiency",
                    "drag",
                    "watts",
                    "alpha",
                    "elevator",
                )
            )
            + "  "
            + (", ".join(x["reasons"]) or "eligible")
        )
    return "\n".join(head) + "\n"


def archive(folder):
    path = folder.parent / (folder.name + "-review.zip")
    with zipfile.ZipFile(
        path.with_suffix(".part"), "w", zipfile.ZIP_DEFLATED, compresslevel=3
    ) as z:
        for pattern in (
            "*.txt",
            "*.jsonl",
            "mesh-outcomes.json",
            "election.json",
            "summary.json",
            "*-selection.json",
            "c-*/*.json",
            "c-*/wall.bin",
        ):
            for f in sorted(folder.glob(pattern)):
                z.write(f, f.relative_to(folder.parent))
    path.with_suffix(".part").replace(path)


def release_scratch(folder):
    for c in folder.glob("c-*"):
        if (c / "geometry/accepted.json").exists():
            shutil.rmtree(c / "geometry")
        for f in c.glob("*-*.npz"):
            if f.stem.rsplit("-", 1)[0] in rank.PANEL:
                f.unlink()
    for stage in folder.glob("slot-*/build"):
        if (stage / "requests.json").exists():
            shutil.rmtree(stage)


def proposal(root, num, seed, history, smoke):
    plan = ev.plan(num, seed, history)
    manual = root / "inject.json"
    if smoke:
        plan["offers"] = plan["offers"][:1]
    elif manual.exists():
        # Non-executable override of a fresh aircraft. Lock all material and mission fields.
        custom = read(manual)
        if not isinstance(custom, dict) or not custom:
            raise ValueError("inject.json needs a nonempty object")
        for k, v in custom.items():
            if k in ev.BOUNDS and k != "v" and k[0:1] != "v":
                lo, hi, _ = ev.BOUNDS[k]
                if type(v) not in (float, int) or not lo <= v <= hi:
                    raise ValueError("Outside bounds " + k)
            elif k in ev.LABELS and k != "wing" and v in list(ev.LABELS[k]):
                pass
            else:
                raise ValueError("Unsupported manual parameter " + k)
        q = plan["offers"][-1][0]
        p = ev.canonical({**q["p"], **custom})
        if any(p[k] != v for k, v in custom.items()):
            raise ValueError("Inactive or conflicting manual fields")
        if any(x["key"] == ev.fingerprint(p) for queue in plan["offers"] for x in queue):
            raise ValueError("Manual proposal duplicates an existing offer")
        plan["offers"][-1].insert(
            0,
            {
                **q,
                "id": f"g{num:03d}manual",
                "origin": "manual",
                "p": p,
                "key": ev.fingerprint(p),
                "heuristic": ev.pop.heuristic(p),
                "mesh_forecast": ev.forecast(p),
                "pred": None,
                "priority": None,
                "early_pred": None,
                "uncertainty": None,
                "rare": None,
            },
        )
        plan["manual"] = custom
    return plan


class Generation:
    def __init__(self, root, number, history, args, make):
        self.root = root
        self.g = number
        self.history = history
        self.args = args
        self.make = make
        self.dir = root / f"gen-{number:03d}"
        self.dir.mkdir(exist_ok=True)
        self.rows = {}
        self.rejected = []
        self.failed = []
        self.status("planning")
        self.plan = once(
            self.dir / "plan.json", lambda: proposal(root, number, args.seed, history, args.smoke)
        )
        if (
            "manual" in self.plan
            and (root / "inject.json").exists()
            and read(root / "inject.json") == self.plan["manual"]
        ):
            (root / "inject.json").rename(self.dir / "injected.json")

    def status(self, phase, detail=""):
        msg = f"Generation {self.g:03d} · {phase} · {detail}"
        print(msg, flush=True)
        write(
            self.root / "progress.json",
            dict(
                generation=self.g,
                phase=phase,
                detail=detail,
                updated=time.time(),
                rows=sorted(self.rows.values(), key=order),
                failures=self.failed,
            ),
        )
        (self.dir / "ranking.txt").write_text(table(self.g, list(self.rows.values())))

    def prepare(self, i, batch):
        slot = self.dir / f"slot-{i:02d}"
        slot.mkdir(exist_ok=True)
        target = slot / "result.json"
        if target.exists():
            return read(target)
        if (self.root / "PAUSE").exists():
            raise InterruptedError("Remove PAUSE to resume")
        if not self.args.smoke and shutil.disk_usage(self.dir).free < 3 * 2**30:
            raise InterruptedError("Less than 3 GiB free. Free space and resume.")
        saved = slot / "build/accepted.json"
        if saved.exists():
            candidate = read(saved)["row"]
            parent = candidate.get("repair", {}).get("source_key", candidate["key"])
            if not any(x["key"] == parent for x in batch):
                raise RuntimeError("Stale mesh parent")
            candidates = [candidate]
        else:
            candidates = batch
        for row in candidates:
            geometry = self.dir / ("c-" + row["id"]) / "geometry"
            if (geometry / "accepted.json").exists():
                data = read(geometry / "accepted.json")
                if data["row"] != row:
                    raise RuntimeError("Recovered mesh mismatch")
                break
        else:
            print(f"  Mesh slot {i} · {batch[0]['role']} · {batch[0]['id']}", flush=True)
            started = time.monotonic()
            src, data = build(slot, batch, self.args.local_mesh)
            if src is None:
                data = dict(rejects=data, row=None)
                write(target, data)
                return data
            data["wall_seconds"] = time.monotonic() - started
            c = self.dir / ("c-" + data["row"]["id"])
            c.mkdir(exist_ok=True)
            src.rename(c / "geometry")
        row = data["row"]
        c = self.dir / ("c-" + row["id"])
        write(c / "parameters.json", row["p"])
        write(c / "ancestry.json", {k: v for k, v in row.items() if k != "p"})
        for name in ("mass", "screen", "mesh", "surface"):
            shutil.copyfile(c / "geometry" / (name + ".json"), c / (name + ".json"))
        write(c / "mesh-audit.json", data["report"] | dict(worker_seconds=data.get("wall_seconds")))
        write(target, data)
        return data

    def run_case(self, row, stage):
        folder = self.dir / ("c-" + row["id"])
        path = folder / (stage + "-result.json")

        def solve():
            try:
                result = evaluate(self.make(folder), row, stage, self.args.smoke)
                result["passes"] = [
                    entry
                    for tag in result["steps"]
                    if (folder / (tag + ".json")).exists()
                    for entry in read(folder / (tag + ".json")).get("passes", [])
                ]
                result["passes"].sort(
                    key=lambda q: ["screen", "shortlist", "final", "refine"].index(q["stage"])
                )
                result["cfd_seconds"] = sum(q["seconds"] for q in result["passes"])
                result["mesh_seconds"] = read(folder / "mesh-audit.json").get("worker_seconds")
                return result
            except (ArithmeticError, mesh517.MeshReject) as ex:
                return dict(error=str(ex), id=row["id"], stage=stage)
            finally:
                if getattr(self.args, "clock", None):
                    self.args.clock.mark()

        result = once(path, solve)
        if "error" in result:
            self.failed.append(result)
            print("  HOLD", result, flush=True)
            self.rows.pop(row["id"], None)
            write(folder / "results.json", result)
            return
        self.rows[row["id"]] = result
        write(folder / "results.json", result)
        print(
            f"  Saved {row['id']} · {stage} · {result['score']:.2f} · {result['watts']:.1f} W · {result['reasons'] or 'eligible'}",
            flush=True,
        )
        return result

    def wave(self, batches, stage, start):
        with ThreadPoolExecutor(self.args.mesh_workers) as workers:
            ready = {}
            for j, batch in enumerate(batches):
                # Keep at most two additional neutral meshes in production.
                for k in range(j, min(j + self.args.mesh_workers + 1, len(batches))):
                    if k not in ready:
                        ready[k] = workers.submit(self.prepare, start + k, batches[k])
                self.status(stage, f"{j + 1}/{len(batches)} · mesh or restart")
                data = ready[j].result()
                self.rejected.extend(data["rejects"])
                if data["row"] is None:
                    self.failed.append(
                        dict(stage=stage, slot=start + j, error="Geometry alternatives exhausted")
                    )
                    continue
                if any(x["key"] == data["row"]["key"] for x in self.rows.values()):
                    self.failed.append(
                        dict(stage=stage, slot=start + j, error="Duplicate repair excluded")
                    )
                    continue
                self.status(stage, f"{j + 1}/{len(batches)} · {data['row']['id']}")
                self.run_case(data["row"], stage)
                if j >= 2 and not self.rows:
                    raise RuntimeError("No successful CFD in first three slots. Inspect failures.")
                if (self.root / "PAUSE").exists():
                    raise InterruptedError("Remove PAUSE to resume")

    def run(self):
        self.wave(self.plan["offers"], "screen", 1)
        initial = list(self.rows.values())
        screens = [{k: x[k] for k in ("id", "key", "p", "score")} for x in initial]
        if not initial:
            raise RuntimeError("No successful screen")
        votes = {}
        for stage, limits in [("shortlist", (10, 18)), ("final", (4, 12))]:
            votes[stage] = {}
            advanced = rank.promote(initial, *limits, reasons=votes[stage])
            write(self.dir / (stage + "-selection.json"), [x["id"] for x in advanced])
            selected = []
            for pos, row in enumerate(advanced, 1):
                if (self.root / "PAUSE").exists():
                    raise InterruptedError("Remove PAUSE to resume")
                self.status(stage, f"{pos}/{len(advanced)} · {row['id']}")
                # Pass the original metadata only. Preserve previous stage results separately.
                result = self.run_case(
                    read(self.dir / ("c-" + row["id"]) / "ancestry.json") | dict(p=row["p"]), stage
                )
                if result:
                    selected.append(result)
            if not selected:
                raise RuntimeError("Every " + stage + " case failed. Inspect candidate results.")
            initial = selected
        if not self.args.smoke:
            experiments = once(
                self.dir / "experiments.json",
                lambda: ev.experiments(self.g, initial, self.history, screens),
            )
            self.wave(experiments, "refine", 27)
        rows = list(self.rows.values())
        parents, votes["parents"] = ev.election(rows)
        write(self.dir / "election.json", votes)
        recs = ev.analysis(rows)
        by_risk = {}
        with (self.dir / "mesh-attempts.jsonl").open("w") as out:
            for record in sorted(self.dir.glob("slot-*/build/attempts/*.json")):
                item = read(record)
                item.update(generation=self.g, slot=record.parents[2].name)
                print(json.dumps(item, allow_nan=False), file=out)
                risk = item["predictions"]["geometry"]["risk"]
                counts = by_risk.setdefault(risk, Counter())
                counts[item["outcome"]] += 1
                if item["outcome"] == "rejected":
                    counts["rejected_" + item["stage"]] += 1
                if item["repair"] and item["outcome"] == "accepted":
                    counts["repaired_designs_accepted"] += 1
        write(self.dir / "mesh-outcomes.json", by_risk)
        self.status("saving", f"{len(parents)} parents")
        return dict(
            generation=self.g,
            rows=rows,
            screens=screens,
            screen_associations=ev.screening_signals(screens),
            eligible=[x["id"] for x in rows if x["eligible"]],
            parents=[x["id"] for x in parents],
            election=votes,
            mesh_outcomes=by_risk,
            leader=parents[0] if parents else None,
            recommendations=recs,
            failures=self.failed,
            rejections=self.rejected,
            proposals=self.plan["count"],
            completed=len(rows),
            functional_only=self.args.smoke,
        )


def publish(root, history):
    best = None
    leaderboard = []
    for h in history:
        leader = h["leader"]
        if leader and (not best or leader["score"] > best["score"]):
            best = leader
        leaderboard.append(
            dict(
                generation=h["generation"],
                best=best,
                leader=leader,
                completed=h["completed"],
                seconds=h.get("seconds"),
                eligible=len(h["eligible"]),
                parents=h["parents"],
            )
        )
    write(root / "leaderboard.json", leaderboard)
    write(
        root / "knowledge.json",
        dict(
            gradients=[r for h in history for r in h["recommendations"]],
            eligible=sum(len(h["eligible"]) for h in history),
        ),
    )
    return best


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("library", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--seed", type=int, default=535)
    cli.add_argument(
        "--plateau",
        type=int,
        default=12,
        help="Generations with no eligible record improvement. Zero disables.",
    )
    cli.add_argument("--mesh-workers", type=int, default=2, choices=[1, 2])
    cli.add_argument(
        "--generations", type=int, default=0, help="Optional total maximum. Default unlimited."
    )
    cli.add_argument("--port", type=int, default=8536)
    cli.add_argument(
        "--local-mesh", action="store_true", help="Use installed Linux v1912 utilities"
    )
    cli.add_argument("--smoke", action="store_true")
    cli.add_argument("--software", action="store_true")
    args = cli.parse_args()
    if args.out is None:
        args.out = Path.home() / ("Osprey-M536-smoke" if args.smoke else "Osprey-M536-night01")
    if args.software and not args.smoke:
        cli.error("Software adapter is only for smoke tests")
    if args.plateau < 0 or args.generations < 0:
        cli.error("Negative limit")
    root = (Path(os.environ.get("OSPREY536_START", ".")) / args.out).resolve()
    root.mkdir(parents=True, exist_ok=True)
    lock = (root / ".lock").open("a")
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    key = source()
    g = SolverLane(args.software)
    config = dict(
        seed=args.seed,
        source=key,
        device=g.info["device"],
        backend=g.info["backend_type"],
        numpy=np.__version__,
        wgpu=wgpu.__version__,
        smoke=args.smoke,
        local_mesh=args.local_mesh,
    )
    if once(root / "campaign.json", lambda: config) != config:
        raise RuntimeError("Different experiment. Choose a new --out folder.")
    print("Campaign", root, config, flush=True)
    import dashboard

    server = dashboard.start(root, args.port)
    history = []
    while (folder := root / f"gen-{len(history) + 1:03d}").joinpath("summary.json").exists():
        history.append(read(folder / "summary.json"))
        if not (root / (folder.name + "-review.zip")).exists():
            archive(folder)
        release_scratch(folder)
    print(f"Restored {len(history)} complete generations", flush=True)
    args.clock = Clock(root)
    try:
        with ThreadPoolExecutor(4) as pool:
            lib = bindings.Library(args.library)

            def make(folder):
                trial = Trials(folder, g, lib, pool, key)
                trial.clock = args.clock
                return trial

            best = publish(root, history)
            verified = False
            while True:
                limit = 1 if args.smoke else args.generations
                if limit and len(history) >= limit:
                    break
                if any((root / n).exists() for n in ("STOP_AFTER_GEN", "PAUSE")):
                    break
                if (
                    best
                    and args.plateau
                    and len(history)
                    - next(
                        h["generation"]
                        for h in history
                        if h["leader"] and h["leader"]["id"] == best["id"]
                    )
                    >= args.plateau
                ):
                    print("Eligible leader plateau reached")
                    break
                if not verified:
                    args.clock.mark("G025 regression")
                    with tempfile.TemporaryDirectory() as d:
                        unpack(Path(d))
                        write(
                            root / "reference.json",
                            control(g, lib, Path(d), pool, not args.smoke, "stock"),
                        )
                    g.release()
                    verified = True
                    print("G025 control passed · excluded from breeding", flush=True)
                args.clock.mark()
                args.clock.generation(len(history) + 1)
                gen = Generation(root, len(history) + 1, history, args, make)
                result = gen.run()
                args.clock.generation(None)
                result["seconds"] = args.clock.times[str(gen.g)]
                result["campaign_seconds"] = args.clock.total
                write(gen.dir / "summary.json", result)
                history.append(result)
                best = publish(root, history)
                archive(gen.dir)
                release_scratch(gen.dir)
                print(
                    f"CHECKPOINT {gen.g:03d} · {result['seconds'] / 60:.1f} min · {result['completed']} ranked · {len(result['eligible'])} eligible · "
                    + (
                        f"best {best['id']} {best['score']:.2f}"
                        if best
                        else "HOLD · no eligible leader"
                    ),
                    flush=True,
                )
    except (KeyboardInterrupt, InterruptedError):
        print("Paused.", sys.exc_info()[1], "Run the same command to resume.")
    except Exception as exc:
        write(
            root / "last-error.json",
            dict(reason=str(exc), type=type(exc).__name__, when=time.time()),
        )
        raise
    finally:
        args.clock.close()
        g.close()
        if server:
            server.shutdown()
        lock.close()


if __name__ == "__main__":
    main()
