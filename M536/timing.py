"""Active time persists across runs. The browser never changes the clock."""

import json, threading, time


class Clock:
    def __init__(self, root):
        self.path = root / "clock.json"
        saved = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.total = saved.get("active", 0.0)
        self.times = saved.get("generations", {})
        self.current = None
        self.started = time.monotonic()
        self.operation = None
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.worker = threading.Thread(target=self._tick, daemon=True)
        self.flush()
        self.worker.start()

    def _tick(self):
        while not self.stop.wait(5):
            self.flush()

    def _charge(self):
        now = time.monotonic()
        dt = now - self.started
        self.total += dt
        if self.current:
            self.times[self.current] = self.times.get(self.current, 0.0) + dt
        self.started = now

    def flush(self):
        with self.lock:
            self._charge()
            snap = dict(
                active=self.total,
                generations=self.times,
                generation=self.current,
                updated=time.time(),
                running=not self.stop.is_set(),
                operation=None,
            )
            if self.operation:
                label, start = self.operation
                snap["operation"] = dict(label=label, seconds=self.started - start)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(snap))
            tmp.replace(self.path)

    def generation(self, number):
        with self.lock:
            self._charge()
            self.current = str(number) if number else None
            self.flush()

    def mark(self, label=None):
        with self.lock:
            self.operation = (label, time.monotonic()) if label else None
            self.flush()

    def close(self):
        self.stop.set()
        self.worker.join()
        self.mark()
