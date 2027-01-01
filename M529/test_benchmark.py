"""Host-side tests with no GPU or compiler required."""

from types import SimpleNamespace as NS
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import Mock
import numpy as np

import benchmark
import scaling
import sync_probe
from lanes import ensure_isolated


class Checks(unittest.TestCase):
    def test_aggregate_rate(self):
        rates = scaling.summary(
            [dict(width=n, steps_per_s=s) for n, s in [(1, 5), (2, 9), (2, 7), (1, 3)]]
        )
        self.assertEqual(rates[1]["speedup"], 2)
        self.assertEqual(rates[1]["efficiency"], 1)
        self.assertEqual(rates[1]["per_step_ms"], 125)

    def test_guard(self):
        lane = NS(private_bytes=100)
        self.assertTrue(scaling.capacity(lane, 0, 0))
        self.assertFalse(scaling.capacity(lane, 1, scaling.RESERVE))
        self.assertTrue(scaling.capacity(lane, 1, scaling.RESERVE + 128 * 1024**2 + 100))

    def test_safety(self):
        ref = dict(loads=[0.0] * 10, step=1, sweeps=[2], pressure=dict(cycles=3, converged=True))
        scaling.check_step(ref, ref)
        for change in [
            dict(sweeps=[3]),
            dict(pressure=dict(cycles=3, converged=False)),
            dict(pressure=dict(cycles=2, converged=True)),
            dict(loads=[0.01] * 10),
            dict(loads=[float("nan")] * 10),
        ]:
            with self.assertRaises(ArithmeticError):
                scaling.check_step({**ref, **change}, ref)

    def test_isolation(self):
        geo = object()

        def new():
            return NS(
                g=NS(buffers=dict(cell=geo, u=object()), static={"cell"}),
                pcg=NS(cpu=NS(factor=object())),
            )

        a, b = new(), new()
        ensure_isolated([a, b])
        b.g.buffers["u"] = a.g.buffers["u"]
        with self.assertRaises(ValueError):
            ensure_isolated([a, b])

    def test_signed_pairs(self):
        def pair(t, d):
            return dict(immediate=dict(seconds=t), deferred=dict(seconds=d))

        delta = sync_probe.estimate([pair(1, 1.25), pair(2, 1.875)])
        self.assertEqual(delta["positive_pairs"], 1)
        self.assertEqual(delta["median_delta_ms"], -62.5)

    def test_pressure_slice(self):
        group = object()
        g = NS(
            catalog={id(group): ("predict",)}, tags={"t": "transport", "p": "pressure", "b": "coarse"}
        )
        read = lambda name: ("read", name, None)
        tape = [read("t"), ("run", [(None, group, 1)], None), read("b"), read("p"), read("p"), read("t")]
        self.assertEqual(sync_probe.pressure_range(g, tape), (1, 5))
        tape[2] = read("t")
        with self.assertRaises(ValueError):
            sync_probe.pressure_range(g, tape)

    def test_deferred_order_and_validation(self):
        for defer in (True, False):
            events = []
            g = Mock()
            g.buffers = {"a": Mock(), "b": Mock()}
            staging = {0: Mock(), 1: Mock()}
            tape = []
            for i, name in enumerate(("a", "b")):
                expected = np.array([i], dtype=np.float32)
                staging[i].map_async.side_effect = lambda mode, i=i: (
                    events.append(("map", i)) or Mock(sync_wait=lambda: events.append(("wait", i)))
                )
                staging[i].read_mapped.return_value = expected.tobytes()
                tape.append(("read", name, expected))
            trial = sync_probe.replay(g, {}, tape, staging, defer, (0, 2))
            self.assertEqual(trial["reads"], 2)
            self.assertEqual(
                events,
                [("map", 0), ("map", 1), ("wait", 0), ("wait", 1)]
                if defer
                else [("map", 0), ("wait", 0), ("map", 1), ("wait", 1)],
            )
            staging[1].read_mapped.return_value = tape[0][2].tobytes()
            with self.assertRaises(ArithmeticError):
                sync_probe.replay(g, {}, tape, staging, defer, (0, 2))

    def test_atomic_save(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.json"
            benchmark.save({"ok": 1}, path)
            with self.assertRaises(ValueError):
                benchmark.save({"ok": float("inf")}, path)
            self.assertEqual(json.loads(path.read_text()), {"ok": 1})


if __name__ == "__main__":
    unittest.main()
