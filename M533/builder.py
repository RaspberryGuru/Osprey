"""Screening schedules for independent airframes. Pure Python, no GPU required."""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "M532" / "ranks.csv"


def schedules(n, plan):
    """Yield cumulative steps and number to advance. Never restart a survivor."""
    first, fraction, finalists = plan
    if first < 160:
        yield first, max(min(finalists, n), math.ceil(fraction * n))
    yield 160, min(finalists, n)
    yield 320, min(finalists, n)


def advance(ids, scores, keep):
    """Lower scores win. Keep boundary ties and unscored designs for review."""
    if len(ids) != len(set(ids)) or keep < 1:
        raise ValueError("Invalid roster")
    known = sorted((scores[k], k) for k in ids if k in scores and math.isfinite(scores[k]))
    if len(known) <= keep:
        return list(ids)
    cutoff = known[keep - 1][0]
    return [
        k for k in ids if k not in scores or not math.isfinite(scores[k]) or scores[k] <= cutoff
    ]


def replay(rows, plan):
    ids = list(rows)
    work = previous = 0
    for end, keep in schedules(len(ids), plan):
        work += (end - previous) * len(ids) * 3
        previous = end
        if end != 320:
            ids = advance(ids, {k: rows[k]["trim" + str(end)] for k in ids}, keep)
    # Campaign rank is read only after all promotion decisions.
    ranks = [rows[k]["campaign"] for k in ids]
    return dict(steps=work, winner=1 in ranks, top4=sum(r <= 4 for r in ranks), survivors=len(ids))


def evaluate(groups, plan):
    rows = {g: replay(values, plan) for g, values in groups.items()}
    return dict(
        plan=list(plan),
        steps=sum(r["steps"] for r in rows.values()),
        winners=sum(r["winner"] for r in rows.values()),
        top4=sum(r["top4"] for r in rows.values()),
        worst=min(r["top4"] for r in rows.values()),
        groups=len(rows),
        misses=[g for g, r in rows.items() if not r["winner"]],
    )


def passes(result):
    return (
        not result["misses"]
        and result["worst"] >= 3
        and result["top4"] >= 0.9 * 4 * result["groups"]
    )


def project(plan, curves, n=32):
    active, last, steps = n, 0, 0
    stages = []
    estimates = {}
    for end, keep in schedules(n, plan):
        stages.append(dict(start=last, end=end, airframes=active, advance=keep))
        steps += 3 * (end - last) * active
        last, active = end, keep
    for name, ms in curves.items():
        if len(ms) != 320 or not all(math.isfinite(x) and x > 0 for x in ms):
            raise ValueError("Need 320 measured step times")
        screen = sum(3 * s["airframes"] * sum(ms[s["start"] : s["end"]]) for s in stages)
        # Scenario only. Three extra full conditions on the finalists.
        estimates[name] = dict(
            three_all_s=3 * n * sum(ms) / 1000,
            three_staged_s=screen / 1000,
            six_all_s=6 * n * sum(ms) / 1000,
            staged_plus_three_s=(screen + 3 * active * sum(ms)) / 1000,
        )
    return dict(
        stages=stages,
        three_steps=steps,
        three_fraction=steps / (3 * 320 * n),
        six_fraction=(steps + 3 * 320 * active) / (6 * 320 * n),
        serial_solver_only=estimates,
    )


def study(curves=None, path=DATA):
    groups = defaultdict(dict)
    with path.open() as f:
        for row in csv.DictReader(f):
            group = groups[row.pop("gen")]
            index = int(row.pop("index"))
            if index in group:
                raise ValueError("Duplicate design")
            group[index] = {k: int(v) for k, v in row.items()}
    if len(groups) < 4:
        raise ValueError("Too few generations")
    for group in groups.values():
        for key in ("campaign", "trim40", "trim80", "trim120", "trim160"):
            if sorted(r[key] for r in group.values()) != list(range(1, len(group) + 1)):
                raise ValueError("Incomplete ranking")
    keys = sorted(groups)
    train = {k: groups[k] for k in keys[:-3]}
    test = {k: groups[k] for k in keys[-3:]}
    options = [
        (i, p, k)
        for i in (40, 80, 120, 160)
        for p in ((0.25, 0.5, 2 / 3, 0.75) if i < 160 else (1,))
        for k in (4, 6, 8, 10, 12)
    ]
    panels = [evaluate(train, plan) for plan in options]
    eligible = [r for r in panels if passes(r)]
    if not eligible:
        raise ValueError("No acceptable training policy")
    picked = min(eligible, key=lambda r: (r["steps"], -r["top4"]))
    plan = picked["plan"]
    validation = evaluate(test, plan)
    return dict(
        training=picked,
        validation=validation,
        validation_ids=keys[-3:],
        retrospective_pass=passes(validation),
        all=evaluate(groups, plan),
        designs=sum(map(len, groups.values())),
        projection=project(plan, curves or {}),
        reference=evaluate(groups, (160, 1, 4)),
        automatic_pruning=False,
    )


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
