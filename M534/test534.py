"""Deterministic tests without a hardware adapter."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
import zipfile

import numpy as np
from airframes import ALPHA, ELEVATOR, deform, roster
from generation import campaign, export, ranking
from selection import CONDITIONS, promote, score, settled, target
from jobs import recover, store_state


class Panel:
    def __init__(self):
        self.calls = []

    def run(self, name, genes, tag, alpha, delta, cap, finish=False):
        self.calls.append((name, tag, cap, finish))
        # Known linear response with a trim point inside the measured envelope.
        a = alpha - ALPHA - 0.1
        d = delta - ELEVATOR + 0.2
        return dict(
            alpha=alpha,
            delta=delta,
            balance=[5 * a + d, 0.01, -0.2 * d - 0.01 * a],
            skin=[40.0, 8.8, 0.0],
            drift=[0.001, 0.001, 0.0001],
            steps=cap,
            settled=cap >= 200,
        )


class TestSelection(unittest.TestCase):
    def test_final_fit(self):
        panel = Panel()
        c = {k: panel.run("cross", None, k, *angles, 320) for k, angles in CONDITIONS.items()}
        a, d, fit = target(c)
        self.assertAlmostEqual(a, ALPHA + 0.1)
        self.assertAlmostEqual(d, ELEVATOR - 0.2)
        c["trim"] = panel.run("cross", None, "trim", a, d, 320) | dict(fit=fit)
        self.assertTrue(score(c, True)["screen"])
        c["low"]["settled"] = False
        self.assertFalse(score(c, True)["screen"])
        c["down"]["balance"][2] = 1
        self.assertEqual(target(c)[2], "unresolved derivatives")

    def test_window(self):
        row = [40, 9, 0.1, 1.0e-6]
        self.assertFalse(settled([row] * 160))
        self.assertTrue(settled([row] * 200))
        self.assertFalse(settled([row] * 180 + [[40, 9, 0.4, 0.01]] * 20))
        self.assertFalse(settled([row] * 190 + [[40, 9, 0.15, 1.0e-6]] * 10))

    def test_diversity(self):
        s = {x: dict(score=v, screen=True) for x, v in zip(["a", "b", "c"], [90, 89, 88])}
        genes = {"a": (0, 0, 0), "b": (0.001, 0, 0), "c": (0, 0.05, 0)}
        self.assertEqual(promote(s, genes, 2), ["a", "c"])
        s["c"]["screen"] = False
        self.assertEqual(promote(s, genes, 2), ["a", "b"])

    def test_all_stages(self):
        f = Panel()
        stages = []

        def check(stage, scores, survivors, cases):
            self.assertIn("Candidate", ranking(stage, scores, survivors))
            json.dumps([cases, scores], allow_nan=False)
            stages.append((len(scores), len(survivors)))

        final = campaign(f, roster(), "full", check)
        self.assertEqual(stages, [(5, 4), (4, 2), (2, 2)])
        self.assertEqual(len(f.calls), 39)
        self.assertEqual(len(set(x[:2] for x in f.calls)), 21)
        self.assertTrue(all(x["screen"] for x in final.values()))

    def test_points(self):
        xyz = np.array(
            [
                [-0.4, 0.07, -0.11],
                [0.285, 0.041, -0.16],
                [0.2, 0.85, -0.015],
                [0.86, 0.13, -0.08],
                [-0.25, 0.35, -0.1],
                [0, 0, -0.1],
            ]
        )
        variants = [deform(xyz, p, ELEVATOR + 2) for p in roster().values()]
        self.assertEqual(len({v.tobytes() for v in variants}), 5)
        for v in variants:
            np.testing.assert_array_equal(v[-2:], xyz[-2:])
            self.assertLess(v[3, 2], xyz[3, 2])
        with self.assertRaises(ValueError):
            deform(xyz, (0, 0, 30), ELEVATOR)

    def test_archive(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            candidate = dest / "gen-001/c-example"
            candidate.mkdir(parents=True)
            (candidate / "down.npz").write_bytes(b"fields")
            (candidate / "down.json").write_text("{}")
            export(dest)
            with zipfile.ZipFile(dest / "Osprey-M534-results.zip") as z:
                self.assertEqual(z.namelist(), ["gen-001/c-example/down.json"])

    def test_full_reference_schedule(self):
        import backend as b
        from unittest.mock import Mock, patch
        from contextlib import ExitStack

        g = Mock()
        dummy = Mock()
        dummy.wall.result.return_value = None

        def reference(e, i, audit):
            return dict(
                step=i,
                kind="hybrid",
                wall=0.1,
                loads=list(b.bench.FOAM[i - 1, 1:4]) + [1.0e-5],
                profile={k: dict(relative_l2=1.0e-8) for k in ("gu", "gp")},
                pressure={"converged": True},
            )

        with ExitStack() as scope:
            for obj, key, value in [
                (b.solve, "Simple", dummy),
                (b, "create", (dummy, {})),
                (b.bench, "restart", None),
                (b, "snapshot", {}),
                (b, "paired_step", None),
                (b, "activate", None),
            ]:
                scope.enter_context(patch.object(obj, key, return_value=value))
            scope.enter_context(patch.object(b, "one", side_effect=reference))
            report = b.control(g, None, None, None, True)
        self.assertEqual(report["audit"]["status"], "SCREEN_PASS")
        self.assertAlmostEqual(report["solver_seconds"], 32)
        self.assertEqual(len(report["paired_seconds"]["trial"]), 2)

    def test_checkpoint(self):
        from types import SimpleNamespace

        writes = {}
        fake = SimpleNamespace(
            read=lambda _: np.ones(8, dtype=np.float32), write=writes.__setitem__
        )
        e = SimpleNamespace(
            fields=["k", "omega"], g=fake, sim=SimpleNamespace(m=SimpleNamespace(nf=2))
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "trial.npz"
            checksum = store_state(path, e, [[1, 2, 3, 4]], "key")
            self.assertEqual(recover(path, e, "key", checksum), [[1, 2, 3, 4]])
            np.testing.assert_array_equal(writes["flow"][:, 0], [1, 1])
            with self.assertRaises(ValueError):
                recover(path, e, "other", checksum)
            path.write_bytes(b"truncated")
            with self.assertRaises(ValueError):
                recover(path, e, "key", checksum)


if __name__ == "__main__":
    unittest.main()
