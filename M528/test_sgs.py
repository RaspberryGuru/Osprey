"""Optional live WebGPU regressions. Run with OSPREY_GPU_TEST=1."""

import os
from types import SimpleNamespace
import unittest

from native import GPU, F, I, np
from engine import Engine


@unittest.skipUnless(os.environ.get("OSPREY_GPU_TEST") == "1", "requires a WebGPU adapter")
class TestSGS(unittest.TestCase):
    def setUp(self):
        g = GPU(True)
        self.addCleanup(g.close)
        self.engine = e = object.__new__(Engine)
        e.sim = SimpleNamespace(m=SimpleNamespace(n=1))
        e.g = g
        e.sum = []
        e.res = "res"
        e.sgs = {}
        # A one-row diagonal problem with zero off-diagonal terms.
        g.buf("mask", 5)
        g.buf("off", np.array([0, 0], I))
        g.buf("edge", 4)
        g.buf("flow", 4)
        g.buf("res", 4)
        g.buf("eq", np.array([41, 1, 1, 0, 1, 0, 0, 0], F))
        g.buf("ids", np.array([0], I))
        g.buf("u", 3)
        op = e.op("sweep", "off edge flow eq mask ids u")
        e.sweeps = {"u": [op, op]}

    def test_representable_fixed_point(self):
        e = self.engine
        # 41*float32(1/41) rounds below 1 on the software Vulkan backend.
        e.g.write("u", np.array([1 / 41, 0, 0], F))
        counts = e.transport("u", [])
        trace = e.sgs["u"]
        self.assertTrue(counts[0] <= 3)
        self.assertEqual(counts[1:], [0, 0])
        if counts[0] == 3:
            self.assertEqual(trace["guarded_components"], [0])
            self.assertGreater(trace["raw"][-1][0], trace["target"][0])
            self.assertLessEqual(trace["checks"][-1]["guarded"][0], trace["target"][0])
        np.testing.assert_allclose(e.g.read("u"), [1 / 41, 0, 0], rtol=4e-7)

    def test_real_defect_still_holds(self):
        e = self.engine
        e.sweeps["u"] = []  # intentionally stall at x=0 with RHS 1
        with self.assertRaisesRegex(ArithmeticError, "exceeded SGS cap"):
            e.transport("u", [])
        self.assertEqual(len(e.sgs["u"]["raw"]), 9)
        self.assertEqual(e.sgs["u"]["guarded_components"], [])

    def test_ordinary_sweep(self):
        e = self.engine
        self.assertEqual(e.transport("u", []), [1, 0, 0])
        self.assertFalse(e.sgs["u"]["checks"])
