"""Aggregate host and GPU clocks separately. Intervals in two workers can overlap."""

from html import escape
from statistics import mean
from overview import table, STYLE


def summary_queue(block):
    lanes = block["lanes"]
    events = [e for l in lanes for e in l["events"] if e["call"] == "submit"]
    n = sum(len(l["steps"]) for l in lanes)
    total = sum(e["wall_ms"] for e in events)
    overlap = sum(l.get("submit_during_peer_read_ms", 0) for l in lanes)
    return dict(
        width=len(lanes),
        steps_s=block["steps_s"],
        clock=block["timestamps_requested"],
        cases_steps=n,
        calls=len(events),
        per_call_ms=total / len(events),
        peak_ms=max(e["wall_ms"] for e in events),
        per_step_ms=total / n,
        thread_ms=sum(e["thread_ms"] for e in events) / n,
        peer_fraction=overlap / total if total and len(lanes) > 1 else None,
        gpu_ms=sum(e["gpu_ms"] for e in events) / n if all("gpu_ms" in e for e in events) else None,
    )


def summary_window(block):
    lane = block["lanes"][0]
    steps = lane["steps"]
    mid = len(steps) // 2

    def stats(part):
        gpu = None
        if all(s["gpu_ms"] is not None for s in part):
            gpu = mean(sum(s["gpu_ms"].values()) for s in part)
        return dict(host=mean(s["wall_ms"] for s in part), gpu=gpu)

    def sample(s):
        return dict(
            step=s["step"], wall=s["wall_ms"], gpu=sum(s["gpu_ms"].values()) if s["gpu_ms"] else None
        )

    return dict(
        save=block["checkpoint"],
        clock=block["timestamps_requested"],
        save_ms=lane["save_ms"],
        first=stats(steps[:mid]),
        second=stats(steps[mid:]),
        before=sample(steps[mid - 1]),
        after=sample(steps[min(len(steps) - 1, mid + 1)]),
    )


def summarize(data):
    queue = [summary_queue(item) for item in data["queue"]]
    windows = [summary_window(item) for item in data["window"]]
    stage = []
    for clock in (False, True):
        steps = [
            s
            for item in data["window"]
            if item["timestamps_requested"] == clock
            for s in item["lanes"][0]["steps"]
        ]
        if not steps:
            continue
        for name in steps[0]["phase_ms"]:
            host = mean(s["phase_ms"][name] for s in steps)
            values = [s["gpu_ms"][name] for s in steps if s["gpu_ms"] and name in s["gpu_ms"]]
            stage.append(
                dict(
                    stage=name,
                    clock=clock,
                    host_ms=host,
                    gpu_ms=mean(values) if len(values) == len(steps) else None,
                )
            )
    return dict(queue=queue, window=windows, stages=stage)


def fmt(x):
    return "—" if x is None else f"{x:.3f}"


def mode(row):
    return "GPU + host" if row["clock"] else "Host"


def html(data):
    summary = data["summary"]
    queues = table(
        [
            "Cases",
            "Trace",
            "Steps/s",
            "Calls",
            "ms/call",
            "Peak ms",
            "ms/step",
            "CPU ms/step",
            "Peer read overlap",
        ],
        [
            [
                x["width"],
                mode(x),
                fmt(x["steps_s"]),
                x["calls"],
                fmt(x["per_call_ms"]),
                fmt(x["peak_ms"]),
                fmt(x["per_step_ms"]),
                fmt(x["thread_ms"]),
                "—" if x["peer_fraction"] is None else f"{100 * x['peer_fraction']:.1f}%",
            ]
            for x in summary["queue"]
        ],
    )
    stages = table(
        ["Trace", "Stage", "Host ms/step", "GPU ms/step"],
        [[mode(x), escape(x["stage"]), fmt(x["host_ms"]), fmt(x["gpu_ms"])] for x in summary["stages"]],
    )
    windows = table(
        [
            "Trace",
            "Save ms",
            "First half",
            "Second half",
            "GPU first",
            "GPU second",
            "Step " + str(summary["window"][0]["before"]["step"]),
            "Step " + str(summary["window"][0]["after"]["step"]),
        ],
        [
            [
                mode(x),
                fmt(x["save_ms"]) if x["save"] else "Off",
                fmt(x["first"]["host"]),
                fmt(x["second"]["host"]),
                fmt(x["first"]["gpu"]),
                fmt(x["second"]["gpu"]),
                fmt(x["before"]["wall"]),
                fmt(x["after"]["wall"]),
            ]
            for x in summary["window"]
        ],
    )
    warnings = [escape(s) for s in sorted(set(data["warnings"]))]
    if data["adapter"]["adapter_type"] == "CPU":
        warnings.append("Software device · ignore absolute timings.")
    if not data["timestamp_info"]["period_ns"]:
        warnings.append("Host timing only · " + escape(data["timestamp_info"]["reason"]))
    series = []
    for i, block in enumerate(data["window"]):
        steps = block["lanes"][0]["steps"]
        series.append(
            (
                [x["wall_ms"] for x in steps],
                [sum(x["gpu_ms"].values()) if x["gpu_ms"] else None for x in steps],
            )
        )
    limit = max(v for pair in series for line in pair for v in line if v is not None) * 1.1
    graphs = []
    for i, (host, gpu) in enumerate(series):

        def line(values, color):
            if any(v is None for v in values):
                return ""
            pts = " ".join(
                f"{40 + 840 * j / (len(values) - 1):.2f},{112 - 100 * v / limit:.2f}"
                for j, v in enumerate(values)
            )
            return f'<polyline stroke="{color}" fill="none" stroke-width="2.3" points="{pts}"/>'

        row = summary["window"][i]
        graphs.append(f"""<b>{i + 1} · {mode(row)} · save {"on" if row["save"] else "off"}</b>
         <svg viewBox="0 0 900 132" style="display:block;width:100%" role="img" aria-label="Step time versus summed GPU intervals">
         <path stroke="#cedbdd" d="M40 12h840M40 112h840"/><path stroke="#8c9ea5" stroke-dasharray="4 4" d="M460 12v100"/>
         <g font-family="system-ui" font-size="12" fill="#344e5a"><text y="16">{limit:.0f}</text><text y="113">0</text>
         <text x="40" y="129">{data["first"]}</text><text x="460" y="129">{data["cut"]}</text><text x="855" y="129">{steps_last(data)}</text></g>
         {line(host, "#0c6771")}{line(gpu, "#bf5a25")}</svg>""")
    sensor = data.get("sensors", {})
    keys = sorted({k for s in sensor.get("samples", []) for k in s} - {"start_ms", "end_ms"})
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Osprey · Queue and GPU profile</title><style>{STYLE}</style><main>
    <header><small>OSPREY / M5.30 · {data["mode"].upper()} · {data["status"]}</small><h1>Compute queue profile</h1>
    {escape(data["adapter"]["device"])} · {escape(data["adapter"]["backend_type"])} · G025</header>
    <section><strong>{" ".join(warnings)}</strong><h2>Where does submit time go?</h2>
    <p>Original driver, identical step-240 restart. Compare per-call and accumulated per-worker time. CPU measures time scheduled on this thread. Peer overlap is the fraction of submission wall time concurrent with the other worker’s blocking reads.</p>
    {queues}<p>Overlap cannot identify a lock owner. Steps/s is aggregate throughput. Additional copy operations inside reads are outside compute submissions.</p></section>
    <section><h2>Repeating steps {data["first"]}–{steps_last(data)}</h2>
    <p>Optimized driver · milliseconds per step. The trial save follows step {data["cut"]} and is timed separately. The last two columns show individual host step times.</p>{windows}
    <p><b style="color:#0c6771">Host elapsed</b> and <b style="color:#bf5a25">GPU compute passes</b> in ms. The dashed line marks the midpoint. Each repeat restores identical initial fields.</p>{"".join(graphs)}</section>
    <section><h2>Stage breakdown</h2>{stages}
    <p>Host calls include waiting for GPU results. Device intervals exclude the gaps between compute passes. These clocks overlap. Timestamp queries can change scheduling, so compare with host-only trials.</p>
    <p>Available system counters · {escape(", ".join(keys)) or "none"}. See the JSON for host-clock samples. Missing frequency or thermal counters leave power management unconfirmed.</p></section></main></html>"""


def steps_last(data):
    return data["first"] + data["count"] - 1
