"""Read completed solver reports locally. Compatible with system Python 3.9."""

import json
import sys
from html import escape
from pathlib import Path
from statistics import median

from builder import study


def compare(reports):
    if not reports or len({r["source"] for r in reports}) != 1:
        raise ValueError("Use one revision")
    summaries = []
    digests = set()
    for r in reports:
        if (
            r["test"] != "Osprey M5.33"
            or r["mode"] != "full"
            or r["software"]
            or r["status"] != "COMPLETE"
        ):
            raise ValueError("Incomplete or software-only replay")
        digests.add(r["plans"]["frozen"]["graph"]["digest"])
        for name in ("native", "frozen"):
            p = r["plans"][name]
            t = p["trajectory"]
            if t["audit"]["status"] != "SCREEN_PASS" or p["control"]["status"] != "SAMPLE_OK":
                raise ValueError("Numerical validation failed")
            projection = study({name: t["ms"]})["projection"]["serial_solver_only"][name]

            def block(label, r=r, name=name):
                return median(
                    b["ms"] for b in r["blocks"] if b["load"] == label and b["plan"] == name
                )

            summaries.append(
                [
                    r["hardware"]["adapter"]["device"],
                    name,
                    f"{sum(t['ms']) / 1000:.1f} s",
                    f"{block('before'):.1f}",
                    f"{block('after'):.1f}",
                    f"{projection['six_all_s'] / 60:.1f}",
                    f"{projection['staged_plus_three_s'] / 60:.1f}",
                ]
            )
    if len(digests) != 1:
        raise ValueError("Frozen graph mismatch")
    return summaries


def render(reports):
    body = "".join(
        "<tr>" + "".join("<td>" + escape(str(c)) + "</td>" for c in row) + "</tr>"
        for row in compare(reports)
    )
    stats = study()
    result = stats["validation"]
    decision = "Review" if stats["retrospective_pass"] else "Hold"
    return f"""<!doctype html><meta charset="utf-8"><title>Osprey · generation budget</title>
<style>body{{max-width:960px;margin:6vh auto;padding:0 20px;background:#102033;color:#e3edf8;
font:17px/1.55 system-ui}}table{{border-collapse:collapse;font-variant-numeric:tabular-nums}}
td,th{{border-bottom:1px solid #34495b;text-align:right;padding:12px}}th,small,b{{color:#80e6c5}}
td:first-child{{text-align:left}}p{{max-width:78ch}}h1{{line-height:1.1}}</style>
<small>OSPREY &nbsp; / &nbsp; M5.33</small><h1>Where the generation time goes</h1>
<p>Measured G025 solves and matched 10-step windows around sustained work. The last two columns estimate serial solver minutes for 32 airframes. Geometry, meshing, restart overhead and exports are excluded.</p>
<table><tr><th>Device</th><th>Graph</th><th>320 steps</th><th>Before<br>ms/step</th><th>After<br>ms/step</th>
<th>6 conditions<br>min</th><th>Staged<br>min</th></tr>{body}</table>
<h2>{decision} · automatic pruning stays off</h2>
<p>Three elevator settings through step 120 for all 32 candidates. Continue 16 to step 160, then 6 to 320. Run three additional full conditions for those six. Timings assume a G025 cost curve and uninterrupted continuation.</p>
<p>On the three later archived generations, screening kept <b>{result["winners"]}/3</b> winners and <b>{result["top4"]}/12</b> top-four places. The target was at least 11 of 12. New geometries need independent confirmation.</p>
<p>Both pressure graphs passed the archived OpenFOAM screen. Fixed-order full solves can include time-dependent variation. Use the alternating short blocks in the JSON to assess graph effects.</p>"""


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit("Usage  compare533.py local.json [rental.json] comparison.html")
    Path(sys.argv[-1]).write_text(
        render([json.loads(Path(p).read_text()) for p in sys.argv[1:-1]]), encoding="utf-8"
    )
