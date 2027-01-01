"""M5.30 • host-call intervals and optionally GPU-side pass timestamps."""

from threading import Lock
from time import thread_time
from types import SimpleNamespace
import math
from lanes import np, wgpu, now
from native import adapter
from queue_profile import ProfileLane


def open_lane(software, host_only, lane_type=None):
    a = adapter(software)
    info = dict(a.info)
    feature = "timestamp-query"
    requested = feature in a.features and not host_only
    reason = "disabled" if host_only else "timestamp-query unavailable"
    period = None
    if requested:
        try:
            d = a.request_device_sync(required_features=[feature])
        except Exception as exc:
            reason = f"Timestamp device unavailable: {exc}"
            d = a.request_device_sync()
        else:
            try:
                # The pinned Python binding exposes the native tick period through CFFI.
                from wgpu.backends.wgpu_native import extras

                tick = float(extras.lib.wgpuQueueGetTimestampPeriod(d.queue._internal))
                if not (math.isfinite(tick) and tick > 0):
                    raise ValueError(tick)
                period = tick
                reason = "available"
            except Exception as exc:
                reason = f"Tick conversion unavailable: {exc}"
    else:
        d = a.request_device_sync()
    source = SimpleNamespace(
        info=info, d=d, q=d.queue, pipelines={}, encoder_lock=Lock(), serial=0, period=period
    )
    lane = (lane_type or TraceLane)(source=source)
    return lane, dict(period_ns=period, reason=reason, advertised=feature in a.features)


def decode_times(ticks, period, wall):
    """Keep device and host clocks separate. Invalid samples cannot imply a zero cost."""
    times = [int(n) for n in ticks]
    if not times or len(times) % 2:
        raise ValueError("timestamp count")
    pairs = list(zip(times[::2], times[1::2]))
    if any(b < a for a, b in pairs):
        raise ValueError("reversed GPU timestamps")
    values = [(b - a) * period / 1e6 for a, b in pairs]
    if not any(values) or sum(values) > wall * 1000 * 1.10 + 2:
        raise ValueError("unusable GPU timestamp scale or values")
    return values


class PassTimes:
    """At most 1024 compute passes per timed interval, resolved after all workers finish."""

    def __init__(self, device):
        self.device = device
        self.count = 0
        self.query = device.create_query_set(type="timestamp", count=2048)
        self.buffer = device.create_buffer(
            size=2048 * 8, usage=wgpu.BufferUsage.QUERY_RESOLVE | wgpu.BufferUsage.COPY_SRC
        )

    def reserve(self):
        if self.count >= 2048:
            raise RuntimeError("Timestamp budget exceeded")
        i = self.count
        self.count += 2
        return dict(query_set=self.query, beginning_of_pass_write_index=i, end_of_pass_write_index=i + 1)

    def read(self, period, wall):
        d = self.device
        encoder = d.create_command_encoder()
        encoder.resolve_query_set(self.query, 0, self.count, self.buffer, 0)
        d.queue.submit([encoder.finish()])
        ticks = np.frombuffer(d.queue.read_buffer(self.buffer, 0, self.count * 8), np.uint64)
        return decode_times(ticks, period, wall)

    def close(self):
        self.query.destroy()
        self.buffer.destroy()


def stage_for(first, previous):
    if first == "stress":
        return "momentum"
    if first in ("predict", "refresh", "spmv", "down"):
        return "pressure"
    if first == "flux":
        return "correction_omega"
    if first == "repair":
        return "viscosity_loads" if previous == "k" else "k"
    if first in ("sweep", "residual"):
        return previous
    raise ValueError("Unclassified pass " + first)


class TraceLane(ProfileLane):
    def __init__(self, source):
        super().__init__(source=source)
        self.period = source.period
        self.events = None
        self.timer = None

    def start_trace(self, origin, timestamps):
        self.clear_stats()
        self.origin = origin
        self.stage = None
        self.events = []
        self.passes = []
        self.timer = PassTimes(self.d) if timestamps and self.period else None

    def finish_trace(self, wall):
        events = self.events
        self.events = None
        warning = None
        if self.timer:
            try:
                weights = self.timer.read(self.period, wall)
                if len(weights) != len(self.passes):
                    raise ValueError("Missing GPU passes")
                for event, dt in zip(self.passes, weights):
                    event["gpu_ms"] = round(dt, 6)
            except ValueError as ex:
                warning = str(ex)
            finally:
                self.drop_timer()
        return dict(events=events, warning=warning)

    def drop_timer(self):
        if self.timer:
            self.timer.close()
        self.timer = None

    def event(self, name, t, cpu, end, **extras):
        event = dict(
            step=self.step_id,
            stage=self.stage,
            call=name,
            start_ms=round((t - self.origin) * 1000, 6),
            wall_ms=round((end - t) * 1000, 6),
            thread_ms=round((thread_time() - cpu) * 1000, 6),
            **extras,
        )
        self.events.append(event)
        return event

    def begin_pass(self, enc):
        if self.timer:
            return enc.begin_compute_pass(timestamp_writes=self.timer.reserve())
        return enc.begin_compute_pass()

    def submit_compute(self, ops):
        if self.events is not None:
            first = self.catalog[id(ops[0][1])][0]
            self.stage = stage_for(first, self.stage)
            self.first = first
            self.n_ops = len(ops)
        super().submit_compute(ops)

    def mark(self, name, start):
        # finish and pack_encode immediately precede their queue.submit calls.
        if self.events is not None and name in ("submit", "pack_submit"):
            ev = self.event(name, start, self.cpu_start, now())
            if name == "submit":
                ev.update(first=self.first, dispatches=self.n_ops)
                self.passes.append(ev)
        stamp = super().mark(name, start)
        if name in ("finish", "pack_encode"):
            self.cpu_start = thread_time()
        return stamp

    def read(self, name, dtype=np.float32):
        if self.events is None or name in self.load_group:
            return super().read(name, dtype)
        start, cpu = now(), thread_time()
        arr = super().read(name, dtype)
        self.event("read", start, cpu, now(), tag=self.tags[name], size=arr.nbytes)
        return arr

    def packed(self, names, tag):
        if self.events is None:
            return super().packed(names, tag)
        start, cpu = now(), thread_time()
        result = super().packed(names, tag)
        self.event("packed", start, cpu, now(), tag=tag, size=sum(x.nbytes for x in result))
        return result


def overlap_ms(events, peer):
    """Intersect host-clock intervals. Read calls cannot overlap within one peer."""
    spans = [
        (p["start_ms"], p["start_ms"] + p["wall_ms"]) for p in peer if p["call"] in ("read", "packed")
    ]
    return sum(
        max(0.0, min(e["start_ms"] + e["wall_ms"], end) - max(e["start_ms"], start))
        for e in events
        if e["call"] == "submit"
        for start, end in spans
    )
