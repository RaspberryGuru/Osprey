"""Screening, powered trim and staged promotion. Angles in degrees and distance in m."""

import math
import numpy as np
from runtime536 import ALPHA, ELEVATOR, interp
from evolution import matrix
from scipy.spatial.distance import cdist

PANEL = {"center": (ALPHA, ELEVATOR), "up": (ALPHA, ELEVATOR - 2), "down": (ALPHA, ELEVATOR + 2)}
EXTRA = {"low": (ALPHA - 0.5, ELEVATOR), "high": (ALPHA + 0.5, ELEVATOR)}


def thrust_slope(alpha, lever):
    a = math.radians(alpha)
    return np.array([2 * math.sin(a), -2 * math.cos(a), -2 * lever])


def change(cases, last, lever):
    bal = lambda k: np.array(cases[k]["balance"])
    da = bal("high") - bal("low")
    de = (bal("down") - bal("up")) / 4
    J = np.column_stack((da, de, thrust_slope(last["alpha"], lever)))
    old = np.array([last[k] for k in ("alpha", "delta", "thrust")])
    if da[0] <= 0 or de[2] >= -1e-4 or abs(np.linalg.det(J)) < 1e-5:
        raise ArithmeticError("Unresolved trim derivative")
    step = np.linalg.solve(J, -np.array(last["balance"]))
    return tuple(
        map(
            float,
            np.clip(old + np.clip(step, [-2, -3, -1.5], [2, 3, 1.5]), [-2, -5, 3.01], [4, 5, 6.49]),
        )
    )


def grade(row, cases, report, final):
    c = cases.get("corrected", cases.get("trim", cases["center"]))
    d = (np.array(cases["down"]["balance"]) - cases["up"]["balance"]) / 4
    W = report["weight_N"]
    balance = np.array(c["balance"])
    elevator = c["delta"]
    drag = c["skin"][1]
    alpha = c["alpha"]
    drift = np.array(c["drift"])
    thrust = c["thrust"]
    pitch_slope = None
    if not final:
        # Provisional linear correction for elevator and thrust only.
        shift = np.clip(-balance[2] / d[2], -2, 2) if d[2] < -1e-4 else 0
        elevator += shift
        balance += shift * d
        drag += shift * (cases["down"]["skin"][1] - cases["up"]["skin"][1]) / 4
        dt = np.clip(balance[1] / 2, -1.35, 2.0)
        thrust += dt
        balance += dt * thrust_slope(alpha, (row["p"]["pivotZ"] - report["cg_mm"][2]) * 0.001)
        drift = np.max([cases[k]["drift"] for k in PANEL], axis=0)
    else:
        pitch_slope = cases["high"]["balance"][2] - cases["low"]["balance"][2]
    _, _, (_, rpm, watts) = interp(np.asarray(report["curve"]), thrust)
    limits = np.array([0.01 * W, 0.15, 0.012])

    def support(e):
        risk = max((np.abs(balance) + e) / limits)
        return 55 / (1 + 0.27 * risk + 0.12 * max(0, alpha - 2, -alpha))

    lift = support(drift)
    reserve = 25 * min(1, max(0, -d[2] / 0.08)) * max(0, 1 - abs(elevator) / 6)
    efficiency = 20 * min(1, 160 / watts)
    duct = c.get("duct")
    reasons = []
    if not final:
        reasons.append("provisional")
    if max((abs(balance) + drift) / limits) > 1:
        reasons.append("balance")
    if d[2] >= -1e-4 or drag <= 0:
        reasons.append("authority or drag")
    if final and pitch_slope >= 0:
        reasons.append("pitch slope")
    if final and not all(v["settled"] for v in cases.values()):
        reasons.append("numerical")
    if duct and duct["flow_status"] in ("flow imbalance", "unresolved"):
        reasons.append("duct")
    return {
        **row,
        "score": float(lift + reserve + efficiency),
        "support": float(lift),
        "reserve": float(reserve),
        "efficiency": float(efficiency),
        "drag": float(drag),
        "alpha": alpha,
        "elevator": float(elevator),
        "thrust": float(thrust),
        "watts": float(watts),
        "rpm": float(rpm),
        "pitch_per_deg": pitch_slope,
        "control_per_deg": float(d[2]),
        "balance": balance.tolist(),
        "weight_N": W,
        "cg_mm": report["cg_mm"],
        "noise": max(0.05, float(support(np.zeros(3)) - lift)),
        "eligible": not reasons,
        "reasons": reasons,
        "final": final,
        "duct": duct,
    }


from specialists import specialists


def promote(rows, lo, hi, reasons=None):
    ranked = sorted(rows, key=lambda a: -a["score"])
    if len(ranked) <= lo:
        return ranked
    cutoff = ranked[lo - 1]
    near = [
        x
        for x in ranked
        if x["score"] >= cutoff["score"] - min(2, max(0.5, x["noise"] + cutoff["noise"]))
    ]
    core = ranked[:lo]
    extra, why = specialists(ranked, core, min(2, hi - lo))
    if reasons is not None:
        reasons.update(why)
    core += extra
    ids = {r["id"] for r in core}
    core += [r for r in near if r["id"] not in ids][: max(0, hi - len(core) - 1)]
    other = [x for x in ranked if x not in core]
    if other and len(core) < hi:
        dist = cdist(matrix(other), matrix(core)).min(axis=1)
        core.append(other[np.argmax(dist + 0.04 * np.array([x["score"] for x in other]))])
    return sorted(core, key=lambda r: -r["score"])
