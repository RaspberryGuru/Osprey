"""Regression tests for native clock units and host clock accounting."""

import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
import numpy as np
from critical import trial
from trace_queue import decode_times, overlap_ms, stage_for
from sensors import select
from trace_summary import summary_queue, summary_window


class TraceTests(unittest.TestCase):
    def test_period_before_float(self):
        base = 2**60
        self.assertEqual(decode_times(np.array([base, base + 3], np.uint64), 10.0, 1.0), [0.00003])
        for times in ([2, 1], [5, 5], [1], [0, 10**10]):
            with self.assertRaises(ValueError):
                decode_times(times, 1.0, 1.0)

    def test_intersection(self):
        calls = [dict(call="submit", start_ms=5, wall_ms=8), dict(call="read", start_ms=14, wall_ms=10)]
        other = [dict(call="read", start_ms=3, wall_ms=6), dict(call="packed", start_ms=11, wall_ms=9)]
        self.assertEqual(overlap_ms(calls, other), 6.0)

    def test_classification(self):
        prev = None
        actual = []
        for first in ("stress", "sweep", "predict", "down", "flux", "repair", "residual", "repair"):
            prev = stage_for(first, prev)
            actual.append(prev)
        self.assertEqual(
            actual,
            [
                "momentum",
                "momentum",
                "pressure",
                "pressure",
                "correction_omega",
                "k",
                "k",
                "viscosity_loads",
            ],
        )

    def test_trial_summary(self):
        g = Mock()
        g.origin = 0
        g.submits = 2
        events = [
            dict(
                step=i,
                stage="pressure",
                call="submit",
                wall_ms=0.5,
                thread_ms=0.125,
                gpu_ms=4.0,
                dispatches=6,
            )
            for i in (181, 182)
        ]
        g.finish_trace.return_value = dict(warning=None, events=events)
        ref = {
            i: dict(
                step=i,
                loads=[0] * 10,
                pressure=dict(converged=True, cycles=3, restarts=0),
                sweeps=[1],
                guarded={},
            )
            for i in (181, 182)
        }
        test = NS(
            g=g, step=lambda: dict(ref[g.step_id], sgs={}, wall=0.01, stages_s={"pressure": 0.005})
        )
        block = trial([test], {}, ref, 181, 2, True, 0)
        self.assertEqual(summary_window(block)["second"]["gpu"], 4.0)
        self.assertEqual(summary_queue(block)["per_call_ms"], 0.5)
        for ev in events:
            del ev["gpu_ms"]
        block = trial([test], {}, ref, 181, 2, False, 0)
        self.assertIsNone(summary_window(block)["first"]["gpu"])

    def test_sensor_allowlist(self):
        self.assertEqual(
            select({"Device Utilization %": 78, "GPU Temperature": 35, "id": 567, "name": "GPU"}),
            {"Device Utilization %": 78, "GPU Temperature": 35},
        )


if __name__ == "__main__":
    unittest.main()
