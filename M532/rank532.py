"""Rebuild anonymous within-generation ranks from M5.17 archives, or replay them."""

import csv
import gzip
import itertools
import json
import zipfile
from math import isfinite
from pathlib import Path
from statistics import mean

DATA = Path(__file__).with_name("ranks.csv")
CUTS = (40, 80, 120, 160, 200, 240)
METRICS = ("lift", "drag", "ld")


def trim_proxy(traces, weight, end):
    """Extrapolate toward zero moment using the local +/-3 degree segment only.
    This never reads the archived trim request, trim trajectory or final score."""

    def loads(trace):
        window = trace[end - (80 if end == 320 else 40) : end]
        return [mean(x[j] for x in window) for j in (1, 2, 5)]

    a, b, c = map(loads, traces)
    near = a if b[2] < 0 else c
    slope = (near[2] - b[2]) / (-3 if b[2] < 0 else 3)
    if slope >= -0.00025:
        return (True, 1e9)
    factor = min(2, abs(b[2] / slope) / 3)
    lift, drag, moment = [x + (y - x) * factor for x, y in zip(b, near)]
    shortfall = abs(lift - weight) / weight
    # Fixed numerical floors and a 9 N drag scale for every generation.
    penalty = max(
        0, (shortfall + 0.02 / weight - 0.005) / 0.05, (abs(moment) + 0.002 - 0.012) / 0.12
    )
    return (penalty > 0, -(55 / (1 + penalty) + 50 * (9 - drag) / 9))


def panel(paths):
    for path in sorted(paths):
        rows = {}
        with zipfile.ZipFile(path) as archive:
            for key in sorted(archive.namelist()):
                if not key.endswith("/cruise.json.gz"):
                    continue
                result = key.replace("/cruise.json.gz", "/result.json")
                if result not in archive.namelist():
                    continue
                r = json.loads(archive.read(result))["payload"]["row"]
                if not r.get("valid"):
                    continue
                payload = json.loads(gzip.decompress(archive.read(key)))["payload"]
                solver = payload["solver"]
                trace = solver["trace"]
                if (
                    len(trace) != 320
                    or not solver["fp64"]
                    or any(x[0] != i for i, x in enumerate(trace, 1))
                ):
                    raise ValueError(key)
                traces = []
                for tag in ["minus", "cruise", "plus"]:
                    entry = json.loads(
                        gzip.decompress(
                            archive.read(key.replace("cruise.json.gz", tag + ".json.gz"))
                        )
                    )["payload"]
                    values = entry["solver"]["trace"]
                    if (
                        entry["condition"] != tag
                        or len(values) != 320
                        or any(x[0] != i for i, x in enumerate(values, 1))
                    ):
                        raise ValueError(key)
                    traces.append(values)
                mass = json.loads(archive.read(key.replace("cruise.json.gz", "mass.json")))
                row = {"campaign": (not r["eligible"], -r["score"])}
                for end in CUTS + (320,):
                    row["trim" + str(end)] = trim_proxy(traces, mass["g"] * 0.00980665, end)
                    window = trace[end - (80 if end == 320 else 40) : end]
                    l, d = [mean(x[j] for x in window) for j in (1, 2)]
                    if not isfinite(l + d) or d <= 0:
                        raise ValueError(key)
                    if (
                        end == 320
                        and max(
                            abs(l - payload["loads"]["lift"]), abs(d - payload["loads"]["drag"])
                        )
                        > 1e-6
                    ):
                        raise ValueError("Archived loads mismatch")
                    for m, v in zip(METRICS, (-l, d, -l / d)):
                        row[m + str(end)] = v
                rows[r["id"]] = row
        if not rows:
            continue
        keys = sorted(rows)
        gen = keys[0][1:4]
        assert all(k[1:4] == gen for k in keys)
        for i, k in enumerate(keys):
            yield dict(
                gen=gen,
                index=i,
                **{
                    metric: sorted(keys, key=lambda k: rows[k][metric]).index(k) + 1
                    for metric in rows[k]
                },
            )


def compare(group, a, b, k=4):
    x = [int(r[a]) for r in group]
    y = [int(r[b]) for r in group]
    n = len(x)
    if n < 2 * k or sorted(x) != list(range(1, n + 1)) or sorted(x) != sorted(y):
        raise ValueError("Rank panel invalid")
    return dict(
        rho=1 - 6 * sum((i - j) ** 2 for i, j in zip(x, y)) / (n * (n * n - 1)),
        recall=sum(i <= k and j <= k for i, j in zip(x, y)) / k,
        winner_in_four=int(x[y.index(1)] <= k),
    )


def evaluate(path=DATA):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    groups = [
        list(g)
        for _, g in itertools.groupby(sorted(rows, key=lambda r: r["gen"]), lambda r: r["gen"])
    ]
    if not groups:
        raise ValueError("Empty rank panel")
    report = dict(generations=len(groups), designs=len(rows), cuts={})
    for end in CUTS + (320,):
        out = {}
        for metric in METRICS + ("ld_to_campaign", "trim_to_campaign"):
            a, b = (
                (metric.split("_")[0] + str(end), "campaign")
                if metric.endswith("_to_campaign")
                else (metric + str(end), metric + "320")
            )
            samples = [compare(g, a, b) for g in groups]
            out[metric] = {k: mean(row[k] for row in samples) for k in samples[0]}
            out[metric]["worst_recall"] = min(r["recall"] for r in samples)
            out[metric]["winner_misses"] = [
                g[0]["gen"] for g, s in zip(groups, samples) if not s["winner_in_four"]
            ]
        report["cuts"][str(end)] = out
    return report


if __name__ == "__main__":
    import sys

    if sys.argv[1:]:
        rows = list(panel(sys.argv[1:]))
        with DATA.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(evaluate(), indent=2))
