"""Opt-in macOS power sampler. Never prompt, collect raw system dumps or change privileges."""

from threading import Event, Thread
import platform
import re
import subprocess
from time import perf_counter


def parse(text):
    stats = {}
    for key, label, unit in [
        ("frequency_MHz", r"GPU HW active frequency", "MHz"),
        ("active_pct", r"GPU HW active residency", "%"),
        ("power_mW", r"GPU Power", "mW"),
    ]:
        hit = re.search(label + r":\s*([\d.]+)\s*" + unit, text, re.IGNORECASE)
        if hit:
            stats[key] = float(hit.group(1))
    return stats


class Power:
    def __init__(self, origin, enabled):
        self.origin = origin
        self.enabled = enabled
        self.done = Event()
        self.samples = []
        self.error = None
        self.thread = None

    def __enter__(self):
        if self.enabled:
            if platform.system() == "Darwin":
                self.thread = Thread(target=self.sample, daemon=True)
                self.thread.start()
            else:
                self.error = "Only available on macOS"
        return self

    def sample(self):
        while not self.done.is_set():
            try:
                begin = perf_counter()
                text = subprocess.check_output(
                    [
                        "/usr/bin/sudo",
                        "-n",
                        "/usr/bin/powermetrics",
                        "--samplers",
                        "gpu_power",
                        "-i",
                        "1000",
                        "-n",
                        "1",
                    ],
                    timeout=5,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                row = parse(text)
                if not row:
                    self.error = "No supported GPU counters in powermetrics output"
                    return
                row.update(
                    start_ms=1000 * (begin - self.origin), end_ms=1000 * (perf_counter() - self.origin)
                )
                self.samples.append(row)
            except (OSError, subprocess.SubprocessError, ValueError) as ex:
                self.error = type(ex).__name__ + " · GPU power counters unavailable or permission expired"
                return

    def __exit__(self, *_):
        self.done.set()
        if self.thread:
            self.thread.join()

    def report(self):
        return dict(requested=self.enabled, samples=self.samples, error=self.error)
