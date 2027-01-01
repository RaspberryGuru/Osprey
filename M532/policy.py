"""Conservative decisions from paired measurements, never from adapter names."""

from statistics import median


def evidence(ratios):
    speed = median(ratios)
    wins = sum(x > 1 for x in ratios)
    return dict(
        median_speedup=speed,
        wins=wins,
        n=len(ratios),
        qualifies=len(ratios) >= 4 and speed >= 1.05 and wins * 4 >= 3 * len(ratios),
    )


def select(out):
    ready = (
        out["mode"] == "full"
        and not out["software"]
        and all(
            out[k]["steps"] == 320 and out[k]["audit"]["status"] == "SCREEN_PASS"
            for k in ["original", "morton"]
        )
    )
    batches = {}
    for width in [2, 4]:
        trials = {(x["epoch"], x["mode"]): x for x in out["batches"] if x["width"] == width}
        if not trials:
            continue
        ratios = []
        for epoch in sorted(set(i for i, m in trials)):
            a, b = [trials[epoch, m] for m in ("serial", "batched")]
            if a["steps"] != b["steps"] or a["starts"] != b["starts"]:
                raise ValueError("Unmatched batch")
            ratios.append(b["steps_s"] / a["steps_s"])
        batches[str(width)] = evidence(ratios)
    layout = evidence([x["original"] / x["morton"] for x in out["ordering"]])
    layout["integrated_speedup"] = out["original"]["seconds"] / (
        out["morton"]["seconds"] + out["layout"]["build_seconds"]
    )
    spatial = ready and layout["qualifies"] and layout["integrated_speedup"] >= 1.05
    # Do not combine independently measured improvements.
    options = [k for k, b in batches.items() if ready and b["qualifies"]]
    width = (
        int(max(options, key=lambda k: (batches[k]["median_speedup"], int(k))))
        if options and not spatial
        else 1
    )
    confirmation = None
    if width > 1:
        a, b = [out["holdout"][m] for m in ("serial", "batched")]
        if (
            a["width"] != width
            or b["width"] != width
            or a["starts"] != b["starts"]
            or a["steps"] != b["steps"]
        ):
            raise ValueError("Mismatched holdout batch")
        confirmation = b["steps_s"] / a["steps_s"]
        if confirmation < 1.05:
            width = 1
    slow = {k: median(x[k] / x["0"] for x in out["contention"]) for k in ("1", "2")}
    return dict(
        schema="osprey.532.1",
        source=out["source"],
        hardware=out["hardware"],
        hierarchy=out["hierarchy"]["digest"],
        qualified=ready,
        scope="G025 with independent fields on shared topology",
        workgroup=128,
        layout="morton" if spatial else "original",
        mode="batched" if width > 1 else "serial",
        width=width,
        confirmation_speedup=confirmation,
        batching_evidence=batches,
        ordering_evidence=layout,
        copy_time_ratio=slow,
        defer_bulk_copies=ready and max(slow.values()) > 1.05,
        early_elimination=False,
    )
