"""Compact offline report for the paired live comparison."""

from html import escape
from overview import STYLE, table


def render_comparison(report):
    a, b = report["baseline"], report["candidate"]
    rows = []
    for title, key, unit in [
        ("Solver time", "seconds", "s"),
        ("Median step", "median_ms", "ms"),
        ("Blocking reads", "reads", ""),
        ("Read payload", "read_bytes", "bytes"),
        ("Compute submissions", "submits", ""),
        ("Dispatches", "dispatches", ""),
        ("Steps using correction guard", "guarded_steps", ""),
    ]:

        def cell(v):
            return (f"{v:,.3f}" if isinstance(v, float) else f"{v:,}") + " " + unit

        rows.append([title, *[cell(run["summary"][key]) for run in (a, b)]])
    metrics = table(["Metric", "M5.28", "M5.29.7"], rows)
    stages = table(
        ["Mean per step", "M5.28 ms", "M5.29.7 ms"],
        [
            [k.replace("_", " "), *[f"{r['summary']['mean_stage_ms'][k]:.2f}" for r in (a, b)]]
            for k in a["summary"]["mean_stage_ms"]
        ],
    )
    profile = report["profile"]
    times = table(
        ["Cases", "Steps/s", "Lock", "Create", "Record", "Finish", "Submit", "Read"],
        [
            [
                r["width"],
                f"{r['steps_per_s']:.2f}",
                *[
                    f"{r['mean_ms'][k]:.3f}"
                    for k in ("lock", "create", "record", "finish", "submit", "read")
                ],
            ]
            for r in profile["costs"]
        ],
    )
    c = report["comparison"]
    full = report["mode"] == "full"
    note = (
        "Continuous trajectory · 320 steps per driver"
        if full
        else "Two independent windows · steps 1–4 and 241–244"
    )
    if report["software"]:
        note += " · Software adapter, disregard timings"
    if profile["skipped"]:
        note += " · Two-case profile skipped for low memory"
    ref = "delta" if full else "sampled_max_abs"
    names = ["Lift (N)", "Drag (N)", "Pitch (N m)", "Cm"]
    audit = table(
        ["Quantity", "M5.28 vs OpenFOAM", "M5.29.7 vs OpenFOAM"],
        [
            [names[i], *[f"{r['openfoam'][ref][i]:+.7g}" for r in (a, b)]]
            for i in range(len(a["openfoam"][ref]))
        ],
    )
    desc = (
        "Signed differences in the mean over steps 241–320."
        if full
        else "Peak absolute differences across all sampled steps, including startup. The sample gate checks step 1 and the mean over steps 241–244."
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Osprey · Live comparison</title><style>{STYLE}</style>
    <main><header><small>OSPREY / M5.29.4–7 · {report["status"]}</small><h1>Live solver comparison</h1>
    {escape(report["adapter"]["device"])} · {escape(report["adapter"]["backend_type"])} · G025 · {report["cells"]:,} cells</header>
    <section><strong>{escape(note)}</strong><h2>{c["speedup"]:.3f}× solver speed · {100 * c["read_reduction"]:.1f}% fewer blocking reads</h2>
    <p>One case at a time. M5.28 ran first. Both used prewarmed kernels and the same starting fields. Setup and independent audits are excluded.</p>{metrics}</section>
    <section><h2>Solver stages</h2>{stages}<p>Stage time includes dependent GPU work and any CPU waits. Each driver runs its own live convergence decisions.</p></section>
    <section><h2>Host calls on the original driver</h2><p>Mean milliseconds per worker step. Intervals overlap across cases. Driver stalls can appear inside API calls.</p>{times}
    <p>Command creation includes opening the pass. Recording includes closing it. Finish finalizes the command buffer. Submit places it on the queue. Reads include waiting for useful GPU work.</p></section>
    <section><h2>Numerical checks</h2><p>Peak differences between drivers were {c["peak_abs"][0]:.3g} N lift, {c["peak_abs"][1]:.3g} N drag and {c["peak_abs"][2]:.3g} N m pitch.
    Transport counts, guarded components, pressure cycles and restarts matched.</p>
    <p>{desc}</p>{audit}<p>OpenFOAM reference · archived FP64 force history. Independent Blood pressure, gradient and load checks ran at selected steps.</p></section>
    </main></html>"""
