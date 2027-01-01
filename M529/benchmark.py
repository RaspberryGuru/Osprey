"""M5.29.1–3 · fixed-work concurrency and CPU/GPU synchronization experiments."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform
import sys
import tempfile

from lanes import HERE, Lane, now, np, prepare, wgpu
import psutil
import scaling
import sync_probe
from overview import render

# Steps per starting state, scaling rounds, pairs per stage per starting state.
MODES = {"smoke": (1, 1, 1), "quick": (4, 2, 4), "full": (4, 4, 8)}


def save(data, path):
    temp = path.with_suffix(".json.part")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8")
    temp.replace(path)


def run(args, report, root, checkpoint):
    count, rounds, pairs = MODES[args.mode]
    report.update(steps_per_state=count, rounds=rounds, pairs=pairs)
    g = Lane(args.software)
    try:
        report["adapter"] = g.info
        report["software"] = g.info["adapter_type"] == "CPU"
        print(g.info["device"], "·", g.info["backend_type"], "· one native queue")
        if report["software"]:
            print("SOFTWARE · correctness only. Disregard speed figures.")
        print("Warming G025 and checking steps 1–4 and 241–244 against OpenFOAM")
        t = now()
        with ThreadPoolExecutor(4) as pool:
            template, states = prepare(g, args.library, root, pool)
            controls, audit = scaling.reference(template, states)
        report.update(
            control=controls,
            audit=audit,
            warmup_s=now() - t,
            shared_bytes=g.shared_bytes,
            private_bytes_per_lane=g.private_bytes,
        )
        print(
            f"  {audit['status']} · {g.shared_bytes / 1e6:.1f} MB shared · "
            f"{g.private_bytes / 1e6:.1f} MB private per case"
        )
        checkpoint("control", controls)
        report["sync"] = sync_probe.measure(
            template, states, controls, pairs, lambda rows: checkpoint("sync", rows)
        )
        report["scaling"] = scaling.ladder(
            template,
            states,
            controls,
            args.max_width,
            count,
            rounds,
            lambda rows: checkpoint("scaling", rows),
        )
        print("In flight   Steps/s   Relative throughput")
        for item in report["scaling"]["summary"]:
            print(f" {item['width']:5}    {item['steps_s']:8.2f}      {item['speedup']:.3f}×")
        report["status"] = "PARTIAL" if report["scaling"]["skipped"] else "SAMPLE_OK"
    finally:
        g.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("mode", choices=MODES, default="quick", nargs="?")
    parser.add_argument("--max-width", type=int, choices=(1, 2, 4, 8), default=8)
    parser.add_argument("--software", action="store_true", help="permit software Vulkan for tests")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    args.library = args.library.resolve()
    path = (args.out or HERE / f"Osprey-M529-{args.mode}.json").resolve()
    if path.suffix != ".json":
        parser.error("Use a .json filename")
    report = dict(
        test="Osprey M5.29.1–3",
        mode=args.mode,
        max_width=args.max_width,
        host=platform.platform(),
        python=sys.version,
        ram_bytes=psutil.virtual_memory().total,
        wgpu=wgpu.__version__,
        numpy=np.__version__,
        psutil=psutil.__version__,
        blood="0.0.28",
        status="INCOMPLETE",
    )
    start = now()

    def checkpoint(key, value):
        report[key] = value
        report["elapsed_s"] = now() - start
        save(report, path)

    print("Saving progress to", path)
    checkpoint("status", "INCOMPLETE")
    try:
        with tempfile.TemporaryDirectory() as temp:
            run(args, report, Path(temp), checkpoint)
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="HOLD", error=type(exc).__name__ + " " + str(exc))
        raise
    finally:
        checkpoint("status", report["status"])
        print(report["status"], "·", path)
    html = path.with_suffix(".html")
    html.write_text(render(report), encoding="utf8")
    print("Offline summary", html)


if __name__ == "__main__":
    main()
