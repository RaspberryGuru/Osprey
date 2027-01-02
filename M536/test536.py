"""Reproducible scheduler integration and analytical tests. No Docker or GPU required."""

from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import io, os, unittest, random, zipfile
import campaign as app
from campaign import ev, read, write


class Analytic:
    # Known local trim at 1 deg, 1 deg and 4.4 N per disk. A speed test
    # here would be meaningless. Only the solver and mesh are substituted.
    report = dict(weight_N=40, cg_mm=[0, 0, -40], curve=[[3, 3700, 170], [6.5, 5500, 300]])

    def case(self, tag, a, e, t, cap, final, capture):
        return dict(
            balance=[4 * (a - 1) - 0.1 * (e - 1), 8.8 - 2 * t, -0.05 * (a - 1) - 0.2 * (e - 1)],
            alpha=a,
            delta=e,
            thrust=t,
            skin=[40, 8.8, 0],
            drift=[0.001, 0.001, 0.0002],
            steps=cap,
            settled=cap >= 200,
        )


def fake_mesh(slot, batch, native):
    target = slot / "build/generated"
    target.mkdir(parents=True, exist_ok=True)
    ledger = slot / "build/attempts"
    ledger.mkdir(exist_ok=True)
    write(
        ledger / "example.json",
        dict(
            id=batch[0]["id"],
            predictions=dict(geometry=dict(risk="ordinary")),
            outcome="accepted",
            repair=None,
        ),
    )
    data = dict(row=batch[0], report=Analytic.report, rejects=[])
    write(target / "accepted.json", data)
    for name in ("mass", "screen", "mesh", "surface"):
        write(target / (name + ".json"), {})
    return target, data


def trial(row, stage):
    result = app.evaluate(Analytic(), row, stage)
    # Deliberately inject a known linear response for selection.
    result["score"] = 50 + sum(
        row["p"][k] / (ev.BOUNDS[k][1] - ev.BOUNDS[k][0]) * 10 for k in ev.available(row)
    )
    return result


class Test536(unittest.TestCase):
    def test_pass_table(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            gen = app.Generation.__new__(app.Generation)
            gen.dir = root
            gen.rows = {}
            gen.args = SimpleNamespace(smoke=False)
            gen.make = lambda folder: Analytic()
            c = root / "c-sample"
            c.mkdir()
            write(c / "mesh-audit.json", dict(worker_seconds=33))
            for tag in app.rank.PANEL:
                write(
                    c / (tag + ".json"),
                    dict(
                        passes=[
                            dict(stage="screen", condition=tag, start=0, end=120, seconds=7),
                            dict(stage="shortlist", condition=tag, start=120, end=160, seconds=2),
                        ]
                    ),
                )
            row = dict(id="sample", p=ev.sample(random.Random(7), 5))
            result = gen.run_case(row, "shortlist")
            self.assertEqual(len(result["passes"]), 6)
            self.assertEqual(result["mesh_seconds"], 33)
            self.assertEqual(result["cfd_seconds"], 27)
            self.assertEqual(gen.run_case(row, "shortlist")["cfd_seconds"], 27)

    def test_specialist_election(self):
        def candidate(name, score, support, reserve, watts, ok=True):
            return dict(
                id=name,
                score=score,
                support=support,
                reserve=reserve,
                watts=watts,
                noise=0.1,
                eligible=ok,
                final=True,
                reasons=[] if ok else ["numerical"],
            )

        rows = [
            candidate("winner", 85, 51, 21, 260),
            candidate("near", 84, 50, 21, 261),
            candidate("economy", 76, 42, 20, 256),
            candidate("held", 70, 45, 21, 230, False),
            candidate("reserve", 78, 42, 24, 263),
            candidate("weak", 77, 43, 19, 265),
        ]
        elected, why = ev.election(rows)
        self.assertEqual([r["id"] for r in elected], ["winner", "near", "economy", "reserve"])
        self.assertEqual(why, {"economy": ["power"], "reserve": ["reserve"]})
        early = [
            dict(r, eligible=False, final=False, reasons=["provisional"] + r["reasons"])
            for r in rows
        ]
        self.assertEqual(ev.election(early), ([], {}))
        why = {}
        app.rank.promote(early, 2, 4, reasons=why)
        self.assertEqual(why, {"economy": ["power"], "reserve": ["reserve"]})

    def test_saved_active_clock(self):
        import timing

        with TemporaryDirectory() as tmp, patch("timing.time.monotonic") as now:
            now.return_value = 0
            root = Path(tmp)
            clock = timing.Clock(root)
            clock.generation(1)
            now.return_value = 12
            clock.mark("center")
            now.return_value = 19
            clock.flush()
            self.assertEqual(read(root / "clock.json")["operation"]["seconds"], 7)
            clock.close()
            now.return_value = 1000
            clock = timing.Clock(root)
            clock.generation(1)
            now.return_value = 1002
            clock.close()
            saved = read(root / "clock.json")
            self.assertFalse(saved["running"])
            self.assertEqual((saved["active"], saved["generations"]["1"]), (21, 21))

    def test_openfoam_lists(self):
        import smooth87, struct

        with TemporaryDirectory() as tmp:
            pm = Path(tmp)
            (pm / "sets").mkdir()
            (pm / "owner").write_bytes(b"nCells: 100;")
            ids = pm / "sets/underdeterminedCells"
            ids.write_bytes(
                b"FoamFile\n15\n(\n" + b"\n".join(str(i).encode() for i in range(15)) + b"\n)\n"
            )
            self.assertEqual(smooth87.flagged(pm), list(range(15)))
            ids.write_bytes(b"\n2(30 20)\n")
            self.assertEqual(smooth87.flagged(pm), [20, 30])
            ids.write_bytes(b"\n2\n(" + struct.pack("<ii", 55, 11) + b")")
            self.assertEqual(smooth87.flagged(pm), [11, 55])
            for bad in [b"\n2(55 55)", b"\n2(2 101)", b"\n3(1 2)"]:
                ids.write_bytes(bad)
                with self.assertRaises(ValueError):
                    smooth87.flagged(pm)

    def test_mesh_diagnostic(self):
        import evidence

        diag = evidence.command_failure(
            ["refineHexMesh"],
            -6,
            "info\nFOAM FATAL ERROR\nlevel 6 to 8\n" + "addr2line: not found\n" * 50,
        )
        self.assertTrue(diag["missing_symbols"])
        self.assertIn("level 6 to 8", diag["first_error"])
        self.assertNotIn("addr2line", diag["first_error"])

    def test_worker_repair_and_resume(self):
        import generate, feasibility

        p = ev.canonical(
            dict(
                ev.sample(random.Random(3), 3),
                podShape="legacy",
                duct="fair",
                fins=4,
                camX=74,
                finX=230,
                finL=71,
            )
        )
        row = dict(id="g001x01", key=ev.fingerprint(p), p=p, origin="cross", pred=55, priority=10)
        self.assertIn("vane_envelope", feasibility.forecast(p)["flags"])
        for key in ("manual", "refine"):
            self.assertFalse(
                list(feasibility.alternatives(dict(row, origin=key), "Vane fairGap", []))
            )
        calls = []

        def worker(folder, r, event):
            calls.append(r["id"])
            if r["id"] == row["id"]:
                raise ev.pop.InvalidGeometry("Vane fairGap")
            event.update(stage="propulsion", mesh_ok=True, geometry_ok=True)
            return dict(grid=dict(cells=100))

        with (
            TemporaryDirectory() as tmp,
            patch.object(generate, "build", worker),
            redirect_stdout(io.StringIO()),
        ):
            d = Path(tmp)
            write(d / "requests.json", [row])
            generate.process(d)
            result = read(d / "accepted.json")["row"]
            self.assertNotEqual(result["key"], row["key"])
            self.assertIn("finX", result["repair"]["changes"])
            before = read(d / "attempts/g001x01.json")
            self.assertIsNone(before["mesh_ok"])
            self.assertFalse(before["geometry_ok"])
            self.assertEqual(before["predictions"]["pred"], 55)
            after = read(d / "attempts" / (result["id"] + ".json"))
            self.assertTrue(after["usable"])
            self.assertIsNone(after["predictions"]["pred"])
            (d / "accepted.json").unlink()
            generate.process(d)
            self.assertEqual(calls, [row["id"], result["id"], result["id"]])

    def test_trim(self):
        row = {"p": ev.sample(random.Random(1), 3)}
        result = app.evaluate(Analytic(), row, "final")
        self.assertTrue(result["eligible"], result)
        self.assertAlmostEqual(result["alpha"], 1, delta=0.002)
        self.assertAlmostEqual(result["elevator"], 1, delta=0.002)
        self.assertFalse(app.evaluate(Analytic(), row, "screen")["eligible"])
        self.assertFalse(app.evaluate(Analytic(), row, "final", True)["eligible"])

    def test_adaptive_parents(self):
        pool = [
            dict(eligible=i != 0, score=s, noise=0.1)
            for i, s in enumerate([100, 52, 51.98, 51, 50.6, 50.4])
        ]
        self.assertEqual(len(ev.elite(pool)), 4)
        pool[-1]["noise"] = 2
        self.assertEqual(len(ev.elite(pool)), 5)
        self.assertFalse(ev.elite(pool[:1]))

    def test_curvature(self):
        p = ev.sample(random.Random(3), 3)
        rows = []
        for j, v in enumerate([-98, -104, -92]):
            score = 80 - 0.1 * (v + 93) ** 2
            rows.append(
                dict(
                    p={**p, "packX": v},
                    id=str(j),
                    guide="packX",
                    parents=["0"] if j else [],
                    role="refine" if j else "cross",
                    score=score,
                    noise=0.1,
                    eligible=True,
                    step=6,
                    support=score,
                    reserve=0,
                    efficiency=0,
                    drag=0,
                    watts=0,
                    alpha=0,
                    elevator=0,
                )
            )
        rec = ev.analysis(rows)[0]
        self.assertTrue(rec["use"])
        self.assertEqual(rec["next"], -93)
        self.assertAlmostEqual(rec["gradient"], 1.0)
        rows[2]["eligible"] = False
        self.assertFalse(ev.analysis(rows)[0]["use"])

    def test_campaign(self):
        actual = app.evaluate

        def evaluate(job, row, stage, smoke):
            with patch.object(app, "evaluate", actual):
                return trial(row, stage)

        opts = SimpleNamespace(mesh_workers=2, smoke=False, seed=535, local_mesh=False)
        with (
            patch("campaign.shutil.disk_usage", return_value=SimpleNamespace(free=10**11)),
            TemporaryDirectory() as directory,
            patch.object(app, "build", fake_mesh),
            patch.object(app, "evaluate", evaluate),
            redirect_stdout(io.StringIO()),
        ):
            root = Path(directory)
            first = app.Generation(root, 1, [], opts, lambda f: Analytic())
            self.assertEqual(first.plan["count"], 32768)
            self.assertEqual(
                len({x["key"] for batch in first.plan["offers"] for x in batch}), 26 * 24
            )
            first.prepare(1, first.plan["offers"][0])
            first.run_case(first.plan["offers"][0][0], "screen")
            (root / "PAUSE").touch()
            with self.assertRaises(InterruptedError):
                first.run()
            (root / "PAUSE").unlink()
            report = app.Generation(root, 1, [], opts, lambda f: Analytic()).run()
            self.assertEqual(report["completed"], 32)
            self.assertEqual(len(report["screens"]), 26)
            self.assertTrue(any(r["use"] for r in report["recommendations"]))
            for x in report["rows"]:
                if x["role"] == "refine":
                    base = next(y for y in report["rows"] if y["id"] == x["parents"][0])
                    self.assertEqual(
                        {k for k in x["p"] if x["p"][k] != base["p"][k]} - {"station"}, {x["guide"]}
                    )

            def forbidden(*args):
                raise AssertionError("Already saved")

            restored = app.Generation(root, 1, [], opts, forbidden).run()
            self.assertEqual(report, restored)
            write(first.dir / "summary.json", report)
            app.archive(first.dir)
            with zipfile.ZipFile(root / "gen-001-review.zip") as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(len(z.read("gen-001/mesh-attempts.jsonl").splitlines()), 32)
                self.assertEqual(report["mesh_outcomes"]["ordinary"]["accepted"], 32)
            app.release_scratch(first.dir)
            following = app.Generation(root, 2, [report], opts, lambda f: Analytic())
            self.assertTrue(following.plan["parents"])
            self.assertTrue(following.plan["early_train"])
            self.assertTrue(
                any(batch[0]["role"] == "gradient" for batch in following.plan["offers"])
            )
            result = following.run()
            self.assertEqual(result["completed"], 32)
            app.publish(root, [report, result])
            self.assertTrue(read(root / "knowledge.json")["gradients"])
            if os.environ.get("OSPREY536_TEST_EXPORT"):
                import shutil

                shutil.copytree(root, os.environ["OSPREY536_TEST_EXPORT"])


if __name__ == "__main__":
    unittest.main()
