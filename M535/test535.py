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


class Test535(unittest.TestCase):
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
            if os.environ.get("OSPREY535_TEST_EXPORT"):
                import shutil

                shutil.copytree(root, os.environ["OSPREY535_TEST_EXPORT"])


if __name__ == "__main__":
    unittest.main()
