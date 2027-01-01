import unittest
from copy import deepcopy

import builder
from compare533 import compare, render


def fixture():
    plan = dict(
        control={"status": "SAMPLE_OK"},
        graph={"digest": "test"},
        trajectory={"ms": [100] * 320, "audit": {"status": "SCREEN_PASS"}},
    )
    return dict(
        test="Osprey M5.33",
        source="test",
        mode="full",
        status="COMPLETE",
        software=False,
        plans={"native": plan, "frozen": deepcopy(plan)},
        hardware={"adapter": {"device": "test <device>"}},
        profile={},
        blocks=[
            dict(load=b, plan=p, ms=100) for b in ("before", "after") for p in ("native", "frozen")
        ],
    )


class TestPlanner(unittest.TestCase):
    def test_retrospective(self):
        r = builder.study()
        self.assertEqual(r["designs"], 228)
        self.assertEqual(r["training"]["plan"], [120, 0.5, 6])
        self.assertEqual(r["validation_ids"], ["025", "028", "031"])
        self.assertEqual(r["validation"]["top4"], 10)
        self.assertFalse(r["retrospective_pass"])
        self.assertEqual((r["all"]["winners"], r["all"]["top4"]), (10, 38))
        self.assertFalse(r["automatic_pruning"])

    def test_unknowns_and_ties_survive(self):
        ids = list(range(6))
        self.assertEqual(
            builder.advance(ids, {0: 1, 1: 2, 2: 2, 3: 4, 4: float("nan")}, 2), [0, 1, 2, 4, 5]
        )
        with self.assertRaises(ValueError):
            builder.advance([1, 1], {1: 2}, 1)

    def test_no_reentry(self):
        rows = {k: dict(trim120=k, trim160=11 - k, campaign=11 - k) for k in range(1, 11)}
        r = builder.replay(rows, [120, 0.5, 4])
        self.assertFalse(r["winner"])
        self.assertEqual(r["top4"], 0)
        self.assertEqual(r["steps"], 3 * (10 * 120 + 5 * 40 + 4 * 160))

    def test_projection(self):
        r = builder.project([120, 0.5, 6], {"example": [10] * 120 + [20] * 40 + [30] * 160})
        self.assertEqual(r["three_steps"], 16320)
        self.assertEqual(r["serial_solver_only"]["example"]["three_staged_s"], 240)
        with self.assertRaises(ValueError):
            builder.project([120, 0.5, 6], {"bad": [1] * 319})

    def test_comparison(self):
        self.assertIn("&lt;device&gt;", render([fixture()]))
        self.assertEqual(len(compare([fixture(), fixture()])), 4)
        for change in (
            {"status": "HOLD"},
            {"mode": "quick"},
            {"source": "other"},
            {"software": True},
        ):
            with self.assertRaises(ValueError):
                compare([fixture(), dict(fixture(), **change)])
        other = fixture()
        other["plans"]["frozen"]["graph"]["digest"] = "other"
        with self.assertRaises(ValueError):
            compare([fixture(), other])


if __name__ == "__main__":
    unittest.main()
