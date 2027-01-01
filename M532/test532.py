import unittest
from copy import deepcopy

from compare532 import compare
from policy import select
from rank532 import compare as ranks
from rank532 import evaluate


def fixture():
    t = dict(steps=320, seconds=10, audit=dict(status="SCREEN_PASS"), cycles=[1])
    hardware = dict(adapter=dict(device="test"), python="test", host="macOS-15")
    out = dict(
        test="Osprey M5.32",
        mode="full",
        status="COMPLETE",
        software=False,
        source="fixture",
        original=t,
        morton=deepcopy(t),
        hierarchy=dict(digest="x"),
        hardware=hardware,
        layout=dict(build_seconds=0.2),
        contention=[{"0": 1, "1": 1.1, "2": 1.2}],
        ordering=[dict(original=12, morton=13)] * 4,
        ranking=evaluate(),
        fixed={
            k: dict(ms=1, calls=1, input_sha256="x", output_sum=1) for k in ["down", "up", "spmv"]
        },
    )
    out["batches"] = [
        dict(epoch=i, mode=k, width=2, steps=32, starts=[241, 1], steps_s=v)
        for i in range(4)
        for k, v in [("serial", 1), ("batched", 1.10)]
    ]
    out["holdout"] = {
        k: dict(width=2, steps=64, starts=[241, 1], steps_s=v)
        for k, v in [("serial", 1), ("batched", 1.06)]
    }
    out["profile"] = select(out)
    return out


class Tests(unittest.TestCase):
    def test_holdout(self):
        r = fixture()
        self.assertEqual(select(r)["width"], 2)
        r["holdout"]["batched"]["steps_s"] = 1.02
        self.assertEqual(select(r)["width"], 1)
        r["holdout"]["serial"]["steps"] = 32
        with self.assertRaises(ValueError):
            select(r)

    def test_no_combination(self):
        r = fixture()
        r["ordering"] = [dict(original=13, morton=12)] * 4
        self.assertEqual(select(r)["layout"], "original")
        r["morton"]["seconds"] = 9
        p = select(r)
        self.assertEqual((p["layout"], p["width"]), ("morton", 1))
        r["software"] = True
        self.assertFalse(select(r)["qualified"])
        self.assertEqual(select(r)["layout"], "original")

    def test_gate(self):
        r = fixture()
        self.assertIn("Matched pressure", compare(r, r))
        for k in ["source", "mode", "hierarchy", "status", "software"]:
            with self.assertRaises(ValueError):
                compare(r, dict(r, **{k: True}))
        other = deepcopy(r)
        other["fixed"]["down"]["input_sha256"] = "bad"
        with self.assertRaises(ValueError):
            compare(r, other)

    def test_ranks(self):
        r = evaluate()
        self.assertEqual((r["generations"], r["designs"]), (10, 228))
        self.assertEqual(r["cuts"]["320"]["ld"]["rho"], 1)
        self.assertEqual(r["cuts"]["160"]["trim_to_campaign"]["winner_misses"], [])
        z = ranks([dict(a=i, b=9 - i) for i in range(1, 9)], "a", "b")
        self.assertEqual((z["rho"], z["recall"]), (-1, 0))


if __name__ == "__main__":
    unittest.main()
