"""Export an offline, script-free report from the M5.28 JSON."""

from html import escape
import json
from pathlib import Path
import sys

import numpy as np

FOAM = np.loadtxt(
    Path(__file__).resolve().parent.parent / "M527/g025_wave.csv", delimiter=",", skiprows=1
)
CSS = """
*{box-sizing:border-box}
body{margin:0 auto;max-width:1020px;padding:3rem 4vw;background:#f6f7f4;color:#1c3736;
font:16px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-variant-numeric:tabular-nums}
header{border-top:4px solid #124e4a;padding-top:.9rem}
h1{font-size:clamp(26px,5vw,48px);letter-spacing:-.04em;line-height:1.08;margin:.7em 0 .25em}
h2{font-size:21px;letter-spacing:-.025em;margin:1.8em 0 .4em}p{max-width:78ch;color:#415b59}
b,small{font-weight:600}small{color:#126b65;letter-spacing:.095em}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:1rem;margin-top:2rem}
aside{border-top:1px solid #9fb6b0;padding:1em 0;font-size:14px}
strong{display:block;font-size:1.55rem;line-height:1.4}
article{background:white;padding:1em 1.4em;margin:1rem 0;border:1px solid #dce3e0;border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:right;padding:9px 5px;border-bottom:1px solid #dce3e0}
th:first-child,td:first-child{text-align:left}
div{overflow-x:auto}
svg{width:100%;min-width:580px;display:block}
text{fill:#425a58;font-size:13px}
@media print{body{padding:0;font-size:13px}article,table,section{break-inside:avoid}}
"""


def table(headers, body):
    def row(values, tag):
        return "<tr>" + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values) + "</tr>"

    return "<div><table>" + row(headers, "th") + "".join(row(v, "td") for v in body) + "</table></div>"


def chart(values, steps):
    """Three separate late-window scales for signed load differences."""
    out = ['<div><svg viewBox="0 0 820 420" role="img" aria-label="Signed differences from OpenFOAM">']
    x = np.linspace(118, 795, len(steps))
    for j, title in enumerate(["Lift · N", "Drag · N", "Pitch · N m"]):
        mid = 68 + j * 133
        v = values[:, j]
        scale = max(float(np.abs(v).max()), 1e-10)
        y = mid - 43 * v / scale
        out.append(f'<text x="0" y="{mid - 42}" font-weight="bold">{title}</text>')
        for i in [1, 0, -1]:
            b = mid - i * 43
            out.append(f'<text x="106" y="{b + 4}" text-anchor="end">{i * scale:.3g}</text>')
            stroke = "#90a9a5" if i == 0 else "#e0e9e7"
            out.append(f'<path d="M118 {b}H795" stroke="{stroke}"/>')
        xy = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y))
        out.append(f'<polyline points="{xy}" fill="none" stroke="#00786d" stroke-width="2"/>')
        if len(x) <= 8:
            out.extend(f'<circle cx="{a}" cy="{b}" r="4" fill="#00786d"/>' for a, b in zip(x, y))
    for i in range(len(x)) if len(x) <= 8 else [0, 19, 39, 59, 79]:
        out.append(f'<text x="{x[i]}" y="410" text-anchor="middle">{steps[i]}</text>')
    return "".join(out) + "</svg></div>"


def render(data):
    a = data["audit"]
    run = data["resident"]
    full = data["mode"] == "full"
    rows = run["rows"]
    steps = [r["step"] for r in rows]
    if steps != (list(range(1, 321)) if full else [1, 2, 3, 4, 241, 242, 243, 244]):
        raise ValueError("Missing steps")
    n = 80 if full else 4
    late = rows[-n:]
    values = np.asarray([r["loads"][:3] for r in late])
    ref = FOAM[[r["step"] - 1 for r in late], 1:4]
    status = escape(a["status"])
    dev = escape(data["adapter"]["device"])
    intro = "Continuous from uniform inflow" if full else "Two short samples with a restart at step 240"
    passed = sum(r["pressure"]["converged"] for r in rows)
    text = f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Osprey M5.28 · G025</title><style>{CSS}</style>
    <header><small>OSPREY &nbsp; / &nbsp; M5.28 &nbsp; / &nbsp; {status}</small>
    <h1>Powered cruise at 15 m/s</h1>{intro} · 450,532 cells<br>{dev}</header>
    <section><aside>Pressure checks<strong>{passed} / {len(rows)}</strong>Steps meeting tolerance</aside>
    <aside>Gradient error<strong>{a["gradient_max"]:.2e}</strong>Peak relative L2 at probes</aside>
    <aside>API traffic<strong>{run["non_audit_bytes_median"]:,.0f} B</strong>Median ordinary step</aside></section>"""
    if "model" in run:
        body = []
        for key, label in [
            ("blood", "Serial Blood"),
            ("colored", "Parallel Blood"),
            ("resident", "Native WebGPU"),
        ]:
            m = data[key]["model"]
            body.append(
                [
                    label,
                    "Measured" if m["measured"] else "Estimate",
                    f"{m['seconds']:.2f}",
                    f"{m['serial_compute_minutes']:.1f}",
                ]
            )
        text += "<h2>Compute time</h2>" + table(
            ["Path", "Single case", "Seconds", "Serial generation · min"], body
        )
        text += f"<p>Projection for {m['conditions']} conditions. Includes case setup. Excludes geometry generation, diagnostics, ranking and images.</p>"
    elif data["adapter"]["adapter_type"] == "CPU":
        text += "<p>Software Vulkan ran the WebGPU kernels on a CPU. These results check the implementation. Apple GPU throughput still needs a Mac benchmark.</p>"
    text += f"<h2>Mean loads, steps {late[0]['step']}–{late[-1]['step']}</h2>"
    body = []
    for j, name in enumerate(["Lift · N", "Drag · N", "Pitch · N m", "Cm"]):
        divisor = 12.442437 if j == 3 else 1.0
        x = ref[:, min(j, 2)].mean() / divisor
        y = values[:, min(j, 2)].mean() / divisor
        body.append([name, f"{x:.7f}", f"{y:.7f}", f"{y - x:+.7f}"])
    text += table(["Quantity", "OpenFOAM FP64", "WebGPU FP32", "Difference"], body)
    text += (
        "<article><b>WebGPU minus OpenFOAM by SIMPLE step</b>"
        + chart(values - ref, steps[-n:])
        + "</article>"
    )
    text += "<h2>Largest absolute differences across all sampled steps</h2>"
    text += (
        "<p>Lift %.4f N, drag %.4f N and pitch %.5f N m. Multicolour updates change the startup trajectory. The late mean limits apply to the averaging window only.</p>"
        % tuple(a["sampled_max_abs"])
    )
    text += "<h2>Geometry edits</h2>"
    edits = data["geometry"]["variants"]
    text += table(
        ["Edit", "Rebuilt tiles", "Active tiles", "Mismatches"],
        [
            [label, r["rebuilt"], r["total"], r["mismatches"]]
            for label, r in zip(
                ["Camera placement", "Duct and fins", "Elevator and rudder", "Span and tip"], edits
            )
        ],
    )
    text += "<p>These 8 mm geometry tests compare the cached surface samples with a clean build. The solver uses the fixed G025 mesh. Only application buffer reads and writes count toward traffic. Setup and independent audits transfer larger fields.</p>"
    text += (
        "<p>One powered condition cannot establish trim, candidate rankings or flight safety.</p></html>"
    )
    return text


if __name__ == "__main__":
    path = Path(sys.argv[1])
    dest = path.with_suffix(".html")
    dest.write_text(render(json.loads(path.read_text())), encoding="utf8")
    print(dest)
