"""CPU tests plus optional WebGPU tests on one-row manufactured systems."""

import os
from types import SimpleNamespace as NS
import unittest

from lanes import F, np
from accelerated import DeviceEngine, decode_prefix, next_block
from queue_profile import ProfileLane
from compare import paired_step, costs


class TestController(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(next_block(1, 1, None), (0, False))
        self.assertEqual(next_block(2, 1, 2), (1, True))
        self.assertEqual(next_block(12, 1, 32), (2, False))
        self.assertEqual(next_block(12.01, 1, None), (4, False))

    def test_no_reactivation(self):
        h = np.zeros(28, F)
        h[0] = 4
        h[4:16] = [10, 10, 10, 1, 5, 5, 3, 1, 3, 7, 4, 1]
        h[16:] = [1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 0]
        mask, count, tol, log = decode_prefix(h, 3, 3)
        self.assertEqual(count.tolist(), [1, 2, 3])
        self.assertFalse(mask[:3].any())
        self.assertEqual(len(log["raw"]), 4)
        h[22] = 1
        with self.assertRaisesRegex(ArithmeticError, "mask disagreement"):
            decode_prefix(h, 3, 3)
        h[22] = 0
        h[7] = np.nan
        with self.assertRaisesRegex(ArithmeticError, "Nonfinite"):
            decode_prefix(h, 3, 3)

    def test_reject_changed_control_path(self):
        row = dict(
            step=1,
            loads=[0.0] * 10,
            sweeps=[1],
            guarded={},
            pressure=dict(converged=True, restarts=0, cycles=1),
        )
        self.assertEqual(paired_step(row, row), [0.0] * 10)
        with self.assertRaisesRegex(ArithmeticError, "Restart"):
            paired_step(dict(row, pressure=dict(row["pressure"], restarts=1)), row)
        with self.assertRaisesRegex(ArithmeticError, "Guarded"):
            paired_step(dict(row, guarded={"u": [1]}), row)

    def test_cost_normalization(self):
        w = dict(
            api_s=dict(create=0.002, record=0.004, finish=0.006, submit=0.008, read=0.010),
            encoder_lock_s=0.001,
            rows=[{}, {}],
        )
        runs = [dict(width=2, steps_per_s=5, batches=[dict(lanes=[w, w])])]
        record = costs(runs)[0]
        self.assertEqual(record["mean_ms"]["submit"], 4.0)
        self.assertEqual(record["steps"], 4)


@unittest.skipUnless(os.environ.get("OSPREY_GPU_TEST") == "1", "requires WebGPU")
class TestDevice(unittest.TestCase):
    def setUp(self):
        self.g = g = ProfileLane(True)
        self.addCleanup(g.close)

    def small_system(self):
        g = self.g
        g.install("transport_gate")
        e = DeviceEngine.__new__(DeviceEngine)
        e.sim = NS(m=NS(n=1))
        e.g = g
        e.sum = []
        e.res = "res"
        e.sgs = {}
        for buf, size in (("mask", 5), ("edge", 4), ("flow", 4), ("res", 4), ("u", 3), ("sgs_gate", 28)):
            g.buf(buf, size)
        g.buf("off", np.array([0, 0], np.int32))
        g.buf("eq", np.array([41, 1, 1, 0, 1, 0, 0, 0], F))
        g.buf("ids", np.array([0], np.int32))
        op = e.op("sweep", "off edge flow eq mask ids u")
        e.sweeps = {"u": [op, op]}
        e.mask_op = g.kernel("transport_gate", 1, "res", "mask", "sgs_gate")
        return e

    def test_guard_and_mask(self):
        e = self.small_system()
        self.assertEqual(e.transport("u", []), [1, 0, 0])
        e.g.write("u", np.array([1 / 41, 0, 0], F))
        count = e.transport("u", [])
        self.assertLessEqual(count[0], 3)
        self.assertEqual(count[1:], [0, 0])
        if count[0] == 3:
            self.assertEqual(e.sgs["u"]["guarded_components"], [0])
        np.testing.assert_allclose(e.g.read("u"), [1 / 41, 0, 0], rtol=4e-7)

    def test_does_not_accept_stalled_transport(self):
        e = self.small_system()
        e.sweeps["u"] = []
        with self.assertRaisesRegex(ArithmeticError, "exceeded SGS cap"):
            e.transport("u", [])
        self.assertEqual(len(e.sgs["u"]["raw"]), 9)

    def test_pressure_sequence(self):
        g = self.g
        g.install("pressure_gate")
        g.buf("state", 6)
        g.buf("scale", np.array([2], F))
        g.buf("raw", 1)
        op = g.kernel("pressure_gate", 1, "raw", "scale", "state")
        for raw, decision in [
            (2, (4, 0)),
            (0.2, (2, 0)),
            (0.199, (2, 1)),
            (0.035, (1, 0)),
            (0.019, (0, 0)),
        ]:
            g.write("raw", np.array([raw], F))
            g.run([op])
            self.assertEqual(tuple(g.read("state")[2:4]), decision)

    def test_pack_has_no_stale_data(self):
        g = self.g
        g.buf("a", np.array([7, 8], F))
        g.buf("b", np.array([1], F))
        g.meter = True
        a, b = g.packed(["a", "b"], "pack")
        g.write("b", np.array([10], F))
        c, d = g.packed(["b", "a"], "pack")
        self.assertEqual((a.tolist(), b.tolist(), c.tolist(), d.tolist()), ([7, 8], [1], [10], [7, 8]))
        self.assertEqual(len(g.reads), 2)
        self.assertEqual(g.download, 24)


if __name__ == "__main__":
    unittest.main()
