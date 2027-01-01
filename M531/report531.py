"""Dependency-free offline profile and cross-machine comparison."""

import argparse
from collections import defaultdict
from html import escape
import json
from pathlib import Path
from statistics import median


def metrics(r):
    result = {}

    def add(group, label, unit, value, lower=True):
        if value is not None:
            result[group, label, unit, lower] = float(value)

    if "pairs" in r:
        for key in ("default", "tuned"):
            ms = median(x[key] for x in r["pairs"])
            add("Live SIMPLE", key.title() + " · paired windows", "ms/step", ms)
        trace = r["trajectory"]
        for key in ("control", "candidate"):
            ms = trace[key + "_seconds"] * 1000 / trace["count"]
            add("Live SIMPLE", key.title() + " · " + str(trace["count"]) + " steps", "ms/step", ms)
        if trace["count"] == 320:
            add(
                "Live SIMPLE",
                "32 cases × one condition × 320 · solver only",
                "min",
                32 * trace["candidate_seconds"] / 60,
            )
    for tag, v in r.get("memory", {}).items():
        key = "nominal_GFLOP_s" if tag == "math" else "logical_GB_s"
        add("Synthetic bandwidth and arithmetic", tag.replace("_", " "), key.replace("_", "/"), v[key], False)
    for name, rec in r.get("tuning", {}).items():
        for width, value in rec["widths"].items():
            add("Workgroup tests", f"{name} · {width}", "ms", value["ms"])
    for name, vals in [
        ("Pressure ordering", r.get("locality", {}).get("results", {})),
        ("Pressure residual", r.get("fusion", {})),
        ("Reduction width", r.get("dot", {})),
    ]:
        for tag, value in vals.items():
            add(name, str(tag), "ms", value["ms"])
    for case in r.get("coarse_orderings", []):
        for key, value in case["results"].items():
            add(f"Coarse ordering · {case['rows']:,} rows", key, "ms", value["ms"])
    batches = defaultdict(list)
    for row in r.get("batching", []):
        batches[(row["width"], row["mode"])].append(row["steps_s"])
    for (width, mode), values in sorted(batches.items()):
        add("Independent solves", f"{width} × {mode}", "steps/s", median(values), False)
    for gap in sorted({p["pause_ms"] for p in r.get("pace", [])}):
        for k, title in [("gpu_ms", "GPU"), ("wall_ms", "solver"), ("with_pause_ms", "with pause")]:
            vals = [p[k] for p in r["pace"] if p["pause_ms"] == gap and p[k] is not None]
            if vals:
                add("Fixed work", f"{gap} ms pause · {title}", "ms", median(vals))
    groups = defaultdict(float)
    for row in r.get("pressure", {}).get("groups", []):
        groups[row["kernel"]] += row["total_ms"]
        add(
            "Pressure dispatches",
            f"{row['kernel']} · {row['items']:,} items × {row['calls']}",
            "ms",
            row["total_ms"],
        )
    for key in sorted(groups, key=groups.get, reverse=True):
        add("Instrumented pressure pass", key, "ms", groups[key])
    return result


def name(r):
    return escape(r["hardware"]["adapter"]["device"])


def validate(runs):
    for r in runs:
        if r.get("test") != "Osprey M5.31" or r.get("status") not in ("COMPLETE", "FUNCTIONAL_ONLY"):
            raise ValueError("Only complete M5.31 reports can be compared")
    for field in ("source", "mode", "experiment", "software"):
        if len({r[field] for r in runs}) != 1:
            raise ValueError("Mismatched " + field)


def render(runs):
    validate(runs)
    pair = len(runs) == 2
    head = """<!doctype html><html lang="en"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
    <title>Osprey · M5.31</title><style>
    *{box-sizing:border-box}body{background:#0b1824;color:#eff8ff;margin:0 auto;padding:3% 5%;max-width:1100px;font:15px/1.5 system-ui;font-variant-numeric:tabular-nums}
    h1{font-size:clamp(26px,4vw,38px);line-height:1.15}header,em{color:#70dfc7;font-style:normal;font-weight:650;letter-spacing:.07em}
    small,p{color:#b6cdd9}article,details{background:#122737;border:1px solid #264659;border-radius:10px;padding:14px;margin:14px 0;overflow:auto}
    summary{cursor:pointer;font-size:17px;font-weight:600}table{border-collapse:collapse;width:100%;margin:10px 0}
    td,th{text-align:right;padding:7px 5px;border-bottom:1px solid #2c4759}td:first-child,th:first-child{text-align:left}th{color:#acc4d1;font-size:13px}
    .up{color:#70dfc7}.down,strong{color:#ffbe75}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:12px}
    .strip{display:flex;height:62px;align-items:flex-end;gap:2px;margin-top:10px}.strip span{background:#61caba;flex:1;min-width:2px}
    </style><header>OSPREY &nbsp; / &nbsp; M5.31</header>"""
    parts = [head, "<h1>" + ("Cross-machine comparison" if pair else "Hardware calibration") + "</h1>"]
    if runs[0]["software"]:
        parts.append("<strong>Software adapter · functional checks only. Ignore timing results.</strong>")
    if pair:
        parts.append(
            "<p>Ratios above 1 favour B. Missing metrics are omitted from ratios. Compare timings only under matched power and load conditions.</p>"
        )
    parts.append("<div class=cards>")
    for i, r in enumerate(runs):
        h = r["hardware"]
        parts.append(
            f"<article><em>{'AB'[i]} &nbsp; {name(r)}</em><p>{escape(h['host'])} · {escape(h['adapter']['backend_type'])} · {h['ram_bytes'] / 2**30:.0f} GiB<br>{escape(r['mode'])} · {r['elapsed_s']:.1f} s · {escape(r['source'][:12])}</p>"
        )
        if "profile" in r:
            v = r["profile"]
            win = "tuned" if v["use_tuned"] else "default"
            parts.append(
                f"<b>{escape(r['trajectory']['candidate']['status'])} · {v['speedup']:.3f}× paired speed · retain {win}</b><p>Tested threads per group<br>"
                + " · ".join(f"{escape(k)} {w}" for k, w in v["tested_widths"].items())
                + "</p>"
            )
            loads = r["trajectory"]["loads"]
            parts.append("<small>Candidate step wall times · hover for loads</small><div class=strip>")
            maximum = max(v["ms"] for v in loads)
            for x in loads:
                lift, drag, moment = x["loads"][:3]
                parts.append(
                    f"""<span title="Step {x["step"]} · {x["ms"]:.2f} ms · lift {lift:.4f} N · drag {drag:.4f} N · pitch {moment:.5f} N m" style="height:{100 * x["ms"] / maximum:.1f}%"></span>"""
                )
            parts.append("</div>")
        if "control" in r:
            parts.append(f"<p>OpenFOAM control · {escape(r['control']['status'])}</p>")
        sensors = r["sensors"]
        keys = sorted({k for row in sensors["samples"] for k in row} - {"start_ms", "end_ms"})
        parts.append("<small>Available telemetry · " + (escape(", ".join(keys)) or "none") + "</small>")
        power = r.get("power", {})
        if power.get("requested"):
            parts.append(
                "<p>GPU power sampler · "
                + escape(power.get("error") or (str(len(power["samples"])) + " samples"))
                + "</p>"
            )
            for key in ("frequency_MHz", "active_pct", "power_mW"):
                series = [s[key] for s in power["samples"] if key in s]
                if series:
                    parts.append(
                        f"<small>{key} · median {median(series):.1f} · range {min(series):.1f}–{max(series):.1f}</small><br>"
                    )
        if r.get("skipped_widths"):
            parts.append("<p>Memory guard skipped widths " + str(r["skipped_widths"]) + "</p>")
        parts.append("</article>")
    parts.append("</div>")
    values = [metrics(r) for r in runs]
    groups = defaultdict(list)
    for key in dict.fromkeys(key for data in values for key in data):
        groups[key[0]].append(key)
    for group, keys in groups.items():
        opened = "" if group in ("Pressure dispatches", "Workgroup tests", "Fixed work") else " open"
        parts.append(
            f"<details{opened}><summary>{group}</summary><table><tr><th>Measurement</th><th>Units</th><th>A</th>"
            + ("<th>B</th><th>B speedup</th>" if pair else "")
            + "</tr>"
        )
        for key in keys:
            _, label, unit, lower = key
            parts.append(f"<tr><td>{escape(label)}</td><td>{escape(unit)}</td>")
            vs = [v.get(key) for v in values]
            for v in vs:
                parts.append("<td>—</td>" if v is None else f"<td>{v:.4g}</td>")
            if pair:
                if all(vs):
                    a, b = vs
                    ratio = a / b if lower else b / a
                    color = "up" if ratio > 1.05 else "down" if ratio < 0.95 else ""
                    parts.append(f'<td class="{color}">{ratio:.3f}×</td>')
                else:
                    parts.append("<td>—</td>")
            parts.append("</tr>")
        parts.append("</table></details>")
    parts.append(
        "<p>Only row workgroup sizes enter integrated validation. Matrix ordering, fusion and reduction experiments use scratch outputs. Pressure profiling splits dispatches and changes timing. Effective bandwidth counts logical bytes. Batch tests share one mesh with private solution fields. Campaign extrapolation excludes meshing, setup and reporting.</p></html>"
    )
    return "".join(parts)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("reports", nargs=2, type=Path)
    cli.add_argument("--out", type=Path, default=Path("Osprey-M531-comparison.html"))
    args = cli.parse_args()
    if args.out.suffix != ".html":
        cli.error("Use .html output")
    args.out.write_text(render([json.loads(p.read_text()) for p in args.reports]), encoding="utf8")
    print(args.out.resolve())
