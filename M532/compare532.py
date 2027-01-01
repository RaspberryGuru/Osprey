"""Compare two saved runs without installing CFD dependencies."""

import html
import json
import sys
from pathlib import Path


def compare(a, b):
    for r in [a, b]:
        if (
            r["test"] != "Osprey M5.32"
            or r["status"] != "COMPLETE"
            or r["software"]
            or r["profile"]["source"] != r["source"]
            or not isinstance(r.get("hierarchy"), dict)
            or r["profile"]["hierarchy"] != r["hierarchy"]["digest"]
        ):
            raise ValueError("Need completed hardware reports")
        if r["mode"] == "full" and not r["profile"]["qualified"]:
            raise ValueError("Full study failed numerical qualification")
    for tag in ["source", "mode", "hierarchy", "ranking"]:
        if a[tag] != b[tag]:
            raise ValueError("Mismatched " + tag)
    for tag in ["down", "up", "spmv"]:
        x, y = a["fixed"][tag], b["fixed"][tag]
        if (x["calls"], x["input_sha256"]) != (y["calls"], y["input_sha256"]):
            raise ValueError("Fixed workload mismatch")
        if not abs(x["output_sum"] - y["output_sum"]) <= 1e-5 * max(abs(x["output_sum"]), 1e-7):
            raise ValueError("Fixed operator output mismatch")
    data = [a, b]
    esc = lambda s: html.escape(str(s))

    def line(name, f):
        return (
            "<tr><td>"
            + esc(name)
            + "</td>"
            + "".join("<td>" + esc(f(r)) + "</td>" for r in data)
            + "</tr>"
        )

    def table(title, items):
        return (
            "<h2>"
            + title
            + "</h2><table>"
            + line("Device", lambda x: x["hardware"]["adapter"]["device"])
            + "".join(line(*item) for item in items)
            + "</table>"
        )

    doc = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
    <title>Osprey M5.32</title><style>body{font:16px/1.5 system-ui;background:#0f1d2a;color:#d8e4ed;max-width:900px;margin:4% auto;padding:0 4%}h1,h2,b{color:#73e4cd}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:8px;border-bottom:1px solid #344c60}td:first-child,th:first-child{text-align:left}tr:first-child{font-weight:bold}small{color:#b5c4d6} @media(max-width:540px){body{font-size:13px}td,th{padding:4px}}</style>
    <b>OSPREY &nbsp; / &nbsp; M5.32</b><h1>Matched pressure hierarchy</h1>"""
    doc += (
        "<p>"
        + esc(a["mode"])
        + " · 450,532 cells · "
        + str(a["original"]["steps"])
        + " live steps per trajectory. Fixed operators use manufactured input. Live runs recompute all coefficients.</p>"
    )
    doc += table(
        "Integrated solver",
        [
            ("OS", lambda r: r["hardware"]["host"].split("-")[1]),
            ("Python", lambda r: r["hardware"]["python"]),
            ("Natural order · seconds", lambda r: round(r["original"]["seconds"], 3)),
            ("Morton · seconds", lambda r: round(r["morton"]["seconds"], 3)),
            ("Morton setup · seconds", lambda r: round(r["layout"]["build_seconds"], 3)),
            ("Natural pressure cycles", lambda r: sum(r["original"]["cycles"])),
            ("OpenFOAM check · Morton", lambda r: r["morton"]["audit"]["status"]),
            ("Recommended order", lambda r: r["profile"]["layout"]),
            (
                "Recommended scheduling",
                lambda r: r["profile"]["mode"] + " × " + str(r["profile"]["width"]),
            ),
        ],
    )
    doc += table(
        "Controlled experiments",
        [
            (k + " · ms", lambda r, k=k: round(r["fixed"][k]["ms"], 3))
            for k in ["down", "up", "spmv"]
        ]
        + [
            (
                "Batch ×" + k + " · speed ratio",
                lambda r, k=k: (
                    round(r["profile"]["batching_evidence"][k]["median_speedup"], 3)
                    if k in r["profile"]["batching_evidence"]
                    else "skipped"
                ),
            )
            for k in ("2", "4")
        ]
        + [
            (
                "CPU copy workers ×" + k + " · time ratio",
                lambda r, k=k: round(r["profile"]["copy_time_ratio"][k], 3),
            )
            for k in ("1", "2")
        ],
    )
    doc += "<p>Higher batch speed ratios are better. CPU copy time ratios above one mean the solve slowed down. Batching uses one mesh with private fields. No automatic campaign changes.</p>"
    doc += "<h2>Historical screening</h2><p>Top four compared with the archived M5.17 campaign rank across 228 valid entries and ten generations. Trim estimates use three elevator conditions. This replay is shared by both hosts.</p><table><tr><th>Steps</th><th>L/D recall</th><th>Trim recall</th><th>Winner kept with trim</th></tr>"
    for end, d in a["ranking"]["cuts"].items():
        t = d["trim_to_campaign"]
        doc += f"<tr><td>{int(end)}</td><td>{d['ld_to_campaign']['recall']:.1%}</td><td>{t['recall']:.1%}</td><td>{t['winner_in_four']:.0%}</td></tr>"
    return (
        doc
        + "</table><p><small>Early windows average 40 steps. The 320-step reference uses the final 80. All results are conditional on this case and the archived population.</small></p>"
    )


if __name__ == "__main__":
    a, b = [json.loads(Path(f).read_text()) for f in sys.argv[1:3]]
    Path(sys.argv[3]).write_text(compare(a, b), encoding="utf8")
