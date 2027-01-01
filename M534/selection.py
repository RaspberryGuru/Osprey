"""Selection in a single half-span design family. All loads are full span."""

import math
import numpy as np
from airframes import ALPHA, ELEVATOR, THRUST, WEIGHT, CG_Z

CONDITIONS = {
    "center": (ALPHA, ELEVATOR),
    "up": (ALPHA, ELEVATOR - 2),
    "down": (ALPHA, ELEVATOR + 2),
    "low": (ALPHA - 0.5, ELEVATOR),
    "high": (ALPHA + 0.5, ELEVATOR),
}
PANEL = ("center", "up", "down")
# Per-axis limits on mean drift and peak-to-peak fluctuation of block means.
DRIFT = np.array([0.04, 0.015, 0.003])
SPREAD = np.array([0.06, 0.02, 0.004])


def settled(trace):
    if len(trace) < 200 or len(trace) % 40:
        return False
    values = np.asarray(trace[-120:])[:, :3]
    means = values.reshape(3, 40, 3).mean(axis=1)
    within = values[-80:].reshape(8, 10, 3).mean(axis=1)
    return bool(
        (abs(np.diff(means, axis=0)) <= DRIFT).all()
        and (np.ptp(within, axis=0) <= SPREAD).all()
        and max(r[3] for r in trace[-80:]) < 1.0e-4
    )


def summarize(trace, alpha):
    rows = np.asarray(trace, dtype=float)
    if rows.ndim != 2 or rows.shape[1] < 4 or not np.isfinite(rows).all():
        raise ArithmeticError("Missing or invalid trace")
    n = min(40, len(rows) // 2)
    if not n:
        raise ValueError("Too few steps")
    v = rows[-n:, :3].mean(axis=0)
    drift = abs(v - rows[-2 * n : -n, :3].mean(axis=0))
    a = math.radians(alpha)
    # Airframe force + reaction of two fixed tractor disks, body +x downstream.
    total = v + 2 * THRUST * np.array([math.sin(a), -math.cos(a), -(-0.078 - CG_Z)])
    return dict(
        skin=v.tolist(),
        balance=(total - [WEIGHT, 0, 0]).tolist(),
        drift=drift.tolist(),
        steps=len(rows),
        settled=settled(trace),
    )


def slope(cases, hi, lo, width):
    return (np.array(cases[hi]["balance"]) - cases[lo]["balance"]) / width


def target(cases):
    # Match lift and pitch at fixed thrust, then measure axial imbalance separately.
    a = slope(cases, "high", "low", 1)
    d = slope(cases, "down", "up", 4)
    J = np.column_stack([a, d])[[0, 2]]
    if a[0] <= 0 or d[2] >= -1.0e-4 or abs(np.linalg.det(J)) < 1.0e-5:
        return ALPHA, ELEVATOR, "unresolved derivatives"
    change = np.linalg.solve(J, -np.array(cases["center"]["balance"])[[0, 2]])
    clipped = np.clip(change, [-0.5, -2], [0.5, 2])
    return (
        float(ALPHA + clipped[0]),
        float(ELEVATOR + clipped[1]),
        ("bounded" if np.any(change != clipped) else "inside"),
    )


def score(cases, final=False):
    d = slope(cases, "down", "up", 4)
    ok = d[2] < -1.0e-4
    if final:
        result = cases["trim"]
        delta = result["delta"]
        balance = np.array(result["balance"])
        drag = result["skin"][1]
        ok = ok and result["fit"] == "inside"
        drift = np.array(result["drift"])
    else:
        result = cases["center"]
        shift = np.clip(-result["balance"][2] / d[2], -2, 2) if ok else 0.0
        delta = ELEVATOR + shift
        balance = np.array(result["balance"]) + shift * d
        drag = result["skin"][1] + shift * d[1]
        drift = np.max([cases[k]["drift"] for k in PANEL], axis=0)
    lift_error, axial, moment = balance
    penalty = max((abs(lift_error) + drift[0]) / (0.01 * WEIGHT), (abs(moment) + drift[2]) / 0.012)
    support = 55 / (1 + penalty)
    authority = 25 * max(0, 1 - abs(delta) / 6) * min(1, max(0, -d[2] / 0.08))
    efficiency = 20 * min(1, 7 / max(7, drag + drift[1]))
    passed = bool(ok and penalty <= 1 and abs(axial) + drift[1] <= 0.15 and drag > 0)
    if final:
        passed = passed and all(c["settled"] for c in cases.values())
    return dict(
        score=float(support + authority + efficiency),
        support=float(support),
        reserve=float(authority),
        efficiency=float(efficiency),
        pitch_slope=float(d[2]),
        elevator_deg=float(delta),
        skin_drag_N=float(drag),
        errors=balance.tolist(),
        screen=passed,
    )


def order(scores):
    return sorted(scores, key=lambda x: (not scores[x]["screen"], -scores[x]["score"], x))


def promote(scores, roster, keep):
    # Keep the leader. Give the final slot to a near-cutoff, geometrically distant design.
    ranked = order(scores)
    if not 2 <= keep <= len(ranked):
        raise ValueError("Invalid cut")
    selected = ranked[: keep - 1]
    cutoff = scores[ranked[keep - 1]]

    def distance(x):
        return min(
            np.linalg.norm((np.array(roster[x]) - roster[y]) / [0.065, 0.075, 0.8])
            for y in selected
        )

    pool = [
        x
        for x in ranked[keep - 1 :]
        if scores[x]["screen"] == cutoff["screen"] and scores[x]["score"] >= cutoff["score"] - 3
    ]
    return selected + [max(pool, key=distance)]
