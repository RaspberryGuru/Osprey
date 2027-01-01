"""Fast tests for calibration, profile transport and reporting. No GPU required."""

import unittest
import numpy as np
import study
from probes import reorder, morton, sizes
from power531 import parse
from types import SimpleNamespace
from report531 import render, validate
from coordinator import Coordinator


class Calibration(unittest.TestCase):
    def test_profile_scope(self):
        good = {k: 128 for k in study.TUNABLE}
        checked = dict(source="current", validated=True, tested_widths=good)
        self.assertEqual(study.check_widths(checked, "current", [128]), good)
        for p in [
            dict(checked, source="old"),
            dict(checked, validated=False),
            dict(checked, tested_widths={}),
            dict(checked, tested_widths=dict(good, spmv=512)),
        ]:
            with self.assertRaises(ValueError):
                study.check_widths(p, "current", [128, 256])

    def test_hardware_limits(self):
        d = SimpleNamespace(
            limits={"max-compute-workgroup-size-x": 512, "max-compute-invocations-per-workgroup": 256}
        )
        self.assertEqual(sizes(SimpleNamespace(d=d)), [32, 64, 128, 256])

    def test_permutation(self):
        rng = np.random.default_rng(531)
        n = 200
        lengths = rng.integers(0, 8, n)
        start = np.r_[0, np.cumsum(lengths)].astype(np.int32)
        col = rng.integers(0, n, start[-1], dtype=np.int32)
        w = rng.standard_normal(len(col))
        x = rng.standard_normal(n)
        xyz = rng.random((n, 3))
        xyz[:, 2] = 0
        for order in [np.argsort(morton(xyz)), rng.permutation(n)]:
            row, idx, coeff = reorder(start, col, w, order)
            for i, j in enumerate(order):
                a, b = slice(row[i], row[i + 1]), slice(start[j], start[j + 1])
                np.testing.assert_array_equal(coeff[a], w[b])
                np.testing.assert_array_equal(x[order][idx[a]], x[col[b]])

    def test_power(self):
        self.assertEqual(
            parse("GPU HW active frequency: 789 MHz\nGPU HW active residency: 87.2%\nGPU Power: 5100 mW"),
            dict(frequency_MHz=789, active_pct=87.2, power_mW=5100),
        )
        self.assertEqual(parse("CPU Power: 901 mW"), {})

    def test_comparison(self):
        a = dict(
            test="Osprey M5.31",
            mode="full",
            experiment="memory",
            status="COMPLETE",
            software=False,
            source="ab12",
            elapsed_s=10,
            hardware=dict(adapter=dict(device="A <test>", backend_type="Metal"), host="x", ram_bytes=2**34),
            memory=dict(copy=dict(logical_GB_s=10)),
            sensors=dict(samples=[]),
        )
        b = dict(a, memory=dict(copy=dict(logical_GB_s=20)))
        html = render([a, b])
        self.assertIn("2.000×", html)
        self.assertIn("&lt;test&gt;", html)
        for key, v in [
            ("mode", "quick"),
            ("source", "cd"),
            ("status", "HOLD"),
            ("experiment", "all"),
            ("software", True),
        ]:
            with self.assertRaises(ValueError):
                validate([a, dict(b, **{key: v})])

    def test_coordinator_variable_lengths(self):
        class Fake(Coordinator):
            def worker(self, e, first, count, ref):
                return [self.request(e, ["a"]) for _ in range(first)]

            def send(self, requests):
                for *_, f in requests:
                    f.set_result(1)

        class SafeFake(Fake):
            def worker(self, *args):
                try:
                    return super().worker(*args)
                finally:
                    self.inbox.put(None)

        c = SafeFake(SimpleNamespace(q=None, d=None), "batched")
        results = c.drive([SimpleNamespace(commands=[]) for _ in range(4)], [2, 7, 4, 1], 1, {})
        self.assertEqual(list(map(len, results)), [2, 7, 4, 1])
        self.assertEqual(c.rounds, 7)


if __name__ == "__main__":
    unittest.main()
