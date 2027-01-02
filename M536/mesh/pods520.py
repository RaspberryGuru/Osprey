"""Validated dome sections are indivisible modules with independently crossed wings, booms, bridge and tail."""

from pathlib import Path
import json, math

MODULES = json.loads(Path(__file__).with_name("modules520.json").read_text())


def normalize_pod(p):
    name = p.get("podShape", "legacy")
    if name == "legacy":
        return
    if name not in MODULES:
        raise ValueError("unknown dome module")
    p.update(MODULES[name])
    p["v"] = [0.01, 0.03, *p["v"][2:]]


def inspect(m, flags):
    paths = m["ductPaths"]
    if len(paths) != {"off": 0, "nose": 1, "twin": 3}[m["p"]["duct"]]:
        flags.append("Pod path count")
    # Conservative segment bounds against the payload and camera yoke.
    gaps = {}
    for box in m["parts"]:
        if box["type"] != "box" or (box["group"] != "payload" and box["name"] != "Camera_Yoke"):
            continue
        for path in paths:
            for a, b in zip(path, path[1:]):
                gap = []
                for i in range(3):
                    r = max(a[i + 2], b[i + 2]) / 2 if i else 0
                    c, h = box["c"][i], box["size"][i] / 2
                    gap.append(max(0, c - h - max(a[i], b[i]) - r, min(a[i], b[i]) - r - c - h))
                name = box["name"]
                gaps[name] = min(gaps.get(name, 1e8), math.hypot(*gap))
    for n, g in gaps.items():
        if g < 1.5:
            flags.append("Dome clearance " + n + " %.2f mm" % g)
    return gaps
