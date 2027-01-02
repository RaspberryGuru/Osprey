"""Reserve a modest number of positions for distinct, nondominated strengths."""

import math


def objectives(row):
    return row["support"], row["reserve"], -row["watts"]


def specialists(rows, core, limit=2):
    # Do not mix early and final observations at this boundary.
    if not core:
        return [], {}
    viable = [
        r
        for r in rows
        if (
            r["eligible"]
            if r["final"]
            else not set(r["reasons"]).difference({"provisional", "balance"})
        )
        and r["watts"] > 0
        and all(map(math.isfinite, objectives(r)))
    ]

    def dominated(r):
        x = objectives(r)
        return any(y != x and all(a >= b for a, b in zip(y, x)) for y in map(objectives, viable))

    front = [r for r in viable if not dominated(r)]
    if not front:
        return [], {}
    winners = {}
    for tag, i in [("power", 2), ("reserve", 1), ("support", 0)]:
        pick = max(front, key=lambda r: (objectives(r)[i], r["score"], -r["noise"]))
        winners.setdefault(pick["id"], []).append(tag)
    ids = {r["id"] for r in core}
    # A near-tie never loses its place to a specialist.
    selected = [next(r for r in front if r["id"] == cid) for cid in winners if cid not in ids][
        :limit
    ]
    return selected, {r["id"]: winners[r["id"]] for r in selected}
