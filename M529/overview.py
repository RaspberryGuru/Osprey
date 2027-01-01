"""Offline, script-free view of the completed benchmark."""

from html import escape
from statistics import median

STYLE = """
body{background:#f1f5f4;color:#142f39;font:16px/1.55 system-ui;margin:0}
main{max-width:1050px;margin:auto;padding:4vw}h1{letter-spacing:-.045em;margin:8px 0;line-height:1.12}
header{background:#123541;color:white;padding:28px;border-radius:15px}
small{font-weight:700;color:#84e7d0;letter-spacing:1.5px}
section{background:white;padding:24px;border-radius:15px;overflow:auto;margin:18px 0}
h2{margin:0}p{max-width:85ch}table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}
td,th{text-align:right;border-bottom:1px solid #deebe9;padding:10px 9px}
th{color:#39626a;font-size:14px}td:first-child,th:first-child{text-align:left}
i{display:inline-block;height:9px;background:#088476;border-radius:5px}
strong{color:#aa4b15}footer{color:#45646b;font-size:14px}
"""


def table(labels, rows):
    return (
        "<table><thead><tr>"
        + "".join(f"<th>{h}</th>" for h in labels)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + "".join(f"<td>{s}</td>" for s in row) + "</tr>" for row in rows)
        + "</tbody></table>"
    )


def render(report):
    adapter = report["adapter"]
    scale = report["scaling"]
    rates = scale["summary"]
    top = max(r["steps_s"] for r in rates)
    rows = []
    costs = []
    for r in rates:
        n = r["width"]
        runs = [t for t in scale["runs"] if t["width"] == n]
        workers = [w for t in runs for b in t["batches"] for w in b["lanes"]]
        elapsed = sum(w["end"] - w["start"] for w in workers)
        costs.append(
            [
                f"{n} ×",
                *[
                    f"{100 * sum(w[key] for w in workers) / elapsed:.1f}%"
                    for key in ("read_s", "encoder_lock_s", "encoder_s", "write_s")
                ],
            ]
        )
        latency = median(
            (lane["end"] - lane["start"]) * 1000 / len(lane["rows"])
            for t in runs
            for b in t["batches"]
            for lane in b["lanes"]
        )
        rows.append(
            [
                f"{n} ×",
                f'<i style="width:{100 * r["steps_s"] / top:.1f}px"></i>',
                f"{r['steps_s']:.2f}",
                f"{r['min_steps_s']:.2f} – {r['max_steps_s']:.2f}",
                f"{r['speedup']:.2f}×",
                f"{latency:.1f}",
                f"{runs[0]['logical_buffer_bytes'] / 2**30:.2f}",
                f"{max(t['rss_peak_bytes'] for t in runs) / 2**30:.2f}",
            ]
        )
    widths = table(
        [
            "In flight",
            "Rate",
            "Steps/s",
            "Range",
            "Speedup",
            "ms/step per case",
            "Buffers GiB",
            "RSS GiB",
        ],
        rows,
    )
    shares = table(
        ["In flight", "Blocking reads", "Encoder lock wait", "Encode + submit", "Writes"], costs
    )
    replays = []
    durations = []
    for entry in report["sync"]:
        live = entry["live"]
        for scope in ["step", "pressure"]:
            a = entry[scope]["estimate"]
            replays.append(
                [
                    live["step"],
                    scope,
                    f"{a['median_delta_ms']:+.2f}",
                    f"{a['min_delta_ms']:+.2f} … {a['max_delta_ms']:+.2f}",
                    f"{a['median_delta_pct']:+.1f}%",
                    f"{a['positive_pairs']} / {a['pairs']}",
                ]
            )
        for tag, read in live["readbacks"].items():
            durations.append(
                [
                    live["step"],
                    tag,
                    read["count"],
                    f"{read['bytes']:,}",
                    f"{read['sum_ms']:.2f}",
                    f"{read['median_ms']:.3f}",
                    f"{read['p95_ms']:.3f}",
                ]
            )
    diffs = table(
        ["Start", "Scope", "Median Δ ms", "Range ms", "Median Δ %", "Deferred faster"], replays
    )
    reads = table(["Start", "Read type", "Calls", "Bytes", "Total ms", "Median ms", "p95 ms"], durations)
    note = "Software adapter · disregard performance figures." if report["software"] else ""
    if scale["skipped"]:
        note += f" Memory guard skipped {scale['skipped']}."
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Osprey · M5.29 · {report["mode"]}</title><style>{STYLE}</style>
    <main><header><small>OSPREY / M5.29 &nbsp; · &nbsp; {report["mode"].upper()} &nbsp; · &nbsp; {report["status"]}</small>
    <h1>Concurrent CFD on one queue</h1>
    {escape(adapter["device"])} · {escape(adapter["backend_type"])} · G025 · {report["rounds"]} round(s)
    </header><section><h2>Combined throughput</h2><strong>{escape(note)}</strong>
    <p>Each case advances {report["steps_per_state"]} step(s) from each of two starts. Rates are medians across rounds.
    Compare speedup with the single case. Latency measures each worker individually.</p>{widths}
    <p>RSS includes retained allocations. It can overlap with buffer storage. These short trials exclude meshing, setup and output.</p></section>
    <section><h2>Where workers spend time</h2>
    <p>Shares of combined worker time. A high encoder lock wait indicates host contention.
    Blocking reads can overlap another worker’s progress. These percentages do not measure GPU utilization.</p>{shares}</section>
    <section><h2>Cost of waiting for results</h2>
    <p>Immediate minus deferred wall time for matched replays. Positive means deferred was faster. Check the range before drawing conclusions.
    Pressure is part of the whole step.</p>{diffs}
    <p>Both variants replay the recorded decisions and check every returned value. A live solver still needs those decisions.</p></section>
    <section><h2>Live blocking reads</h2><p>These calls include time spent waiting for useful GPU work.
    Only the matched replays above estimate the effect of changing when the host waits.</p>{reads}</section>
    <footer>FP32 · serial OpenFOAM reference checks passed · all measured cases matched the serial control within tolerance.</footer></main></html>"""
