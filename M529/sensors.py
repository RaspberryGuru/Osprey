"""Optional read-only macOS counters. No privileged helper, identifiers or raw dumps."""

from threading import Thread, Event
from time import perf_counter
import platform, subprocess, plistlib, re


def select(stats):
    return {
        k: v
        for k, v in stats.items()
        if type(v) in (float, int)
        and re.search(r"(?i)(utilization|frequency|clock|temperature|power \(mw\))", k)
    }


def read(cmd):
    return subprocess.check_output(cmd, timeout=2, stderr=subprocess.DEVNULL)


class Sampler:
    def __init__(self, origin, requested):
        self.origin = origin
        self.requested = requested
        self.samples = []
        self.done = Event()
        self.thread = None
        self.errors = set()

    def __enter__(self):
        if self.requested and platform.system() == "Darwin":
            self.thread = Thread(target=self.sample, daemon=True)
            self.thread.start()
        return self

    def sample(self):
        while not self.done.is_set():
            row = dict(start_ms=(perf_counter() - self.origin) * 1000)
            try:
                nodes = plistlib.loads(
                    read(["/usr/sbin/ioreg", "-a", "-r", "-c", "AGXAccelerator", "-d", "1"])
                )
                if nodes:
                    row.update(select(nodes[0].get("PerformanceStatistics", {})))
            except Exception as exc:
                self.errors.add("ioreg " + type(exc).__name__)
            try:
                output = read(["/usr/bin/pmset", "-g", "therm"]).decode(errors="replace")
                for key, value in re.findall(
                    r"(GPU_Speed_Limit|CPU_Speed_Limit|CPU_Scheduler_Limit)\s*=\s*(\d+)", output
                ):
                    row[key] = int(value)
            except Exception as exc:
                self.errors.add("pmset " + type(exc).__name__)
            row["end_ms"] = (perf_counter() - self.origin) * 1000
            self.samples.append(row)
            if self.done.wait(1.0):
                return

    def __exit__(self, *_):
        self.done.set()
        if self.thread:
            self.thread.join()

    def report(self):
        return dict(
            requested=self.requested,
            available=any(len(v) > 2 for v in self.samples),
            samples=self.samples,
            errors=sorted(self.errors),
        )
