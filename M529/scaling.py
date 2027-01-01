"""Single-queue, multiple independent host workers. Never sum overlapping wall times."""

import statistics as stats
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, Thread
import psutil
from lanes import bench, ensure_isolated, fork, np, now, restore

GIB = 1024**3
RESERVE = 2 * GIB
LIMITS = [0.001, 0.001, 0.0002, 1e-6, 0.001, 0.001, 0.0002, 0.001, 0.001, 0.0002]


def check_step(row, ref):
    values = np.asarray(row["loads"])
    if not np.all(np.isfinite(values)) or not row["pressure"]["converged"]:
        raise ArithmeticError(f"Step {row['step']} failed a load or pressure gate")
    if row["sweeps"] != ref["sweeps"] or row["pressure"]["cycles"] != ref["pressure"]["cycles"]:
        raise ArithmeticError(f"Iteration count changed at step {row['step']}")
    err = abs(values - ref["loads"])
    if not np.all(err <= LIMITS):
        raise ArithmeticError(f"Step {row['step']} load/continuity difference {err.tolist()}")
    return err


def reference(e, states):
    rows = []
    for first, state in states.items():
        restore(e.g, state)
        for i in range(first, first + 4):
            row = e.step(audit=i in (first, first + 3))
            row.update(step=i)
            rows.append(row)
    audit = bench.audit(rows, False)
    if audit["status"] != "SAMPLE_OK":
        raise ArithmeticError(str(audit))
    return rows, audit


def summarize_reads(reads):
    result = {}
    for tag in sorted(set(x[0] for x in reads)):
        subset = [x for x in reads if x[0] == tag]
        times = [x[2] * 1000 for x in subset]
        result[tag] = dict(
            count=len(times),
            bytes=sum(x[1] for x in subset),
            sum_ms=sum(times),
            median_ms=stats.median(times),
            p95_ms=float(np.percentile(times, 95)),
        )
    return result


def trial(e, first, count, barrier):
    g = e.g
    g.clear_stats()
    g.meter = True
    try:
        barrier.wait(timeout=60)
        begin = now()
        rows = []
        for step in range(first, first + count):
            row = e.step()
            row["step"] = step
            rows.append(row)
        end = now()
        return dict(
            start=begin,
            end=end,
            rows=rows,
            readbacks=summarize_reads(g.reads),
            read_s=sum(x[2] for x in g.reads),
            submits=g.submits,
            dispatches=g.dispatches,
            **(
                dict(api_s=dict(g.api), api_peak_s=dict(g.peak), api_calls=dict(g.calls))
                if hasattr(g, "api")
                else {}
            ),
            encoder_s=g.encoder_s,
            encoder_lock_s=g.lock_s,
            write_s=g.write_s,
            upload_bytes=g.upload,
            download_bytes=g.download,
        )
    finally:
        g.meter = False


class Memory:
    """Host and unified memory indicators. Device buffers may also be resident in RSS."""

    def __init__(self):
        self.process = psutil.Process()
        self.stop = Event()
        self.high = 0
        self.low = psutil.virtual_memory().available
        self.thread = Thread(target=self.monitor, daemon=True)

    def sample(self):
        self.high = max(self.high, self.process.memory_info().rss)
        self.low = min(self.low, psutil.virtual_memory().available)

    def monitor(self):
        while not self.stop.wait(0.2):
            self.sample()

    def __enter__(self):
        self.sample()
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()
        self.sample()


def batch(pool, lanes, states, ref, count, swap):
    starts = [241 if (i + swap) % 2 else 1 for i in range(len(lanes))]
    q = lanes[0].g.q
    reset = now()
    for e, first in zip(lanes, starts):
        restore(e.g, states[first])
    q.on_submitted_work_done_sync()
    upload = now() - reset
    gate = Barrier(len(lanes) + 1)
    futures = [pool.submit(trial, e, a, count, gate) for e, a in zip(lanes, starts)]
    gate.wait(timeout=60)
    all_results = [f.result() for f in futures]
    q.on_submitted_work_done_sync()
    begin = min(x["start"] for x in all_results)
    end = max(x["end"] for x in all_results)
    duration = end - begin
    peak = np.zeros(len(LIMITS))
    for i, item in enumerate(all_results):
        item["start"] -= begin
        item["end"] -= begin
        for row in item["rows"]:
            try:
                err = check_step(row, ref[row["step"]])
            except ArithmeticError as exc:
                raise ArithmeticError(f"Lane {i} · {exc}") from exc
            peak = np.maximum(peak, err)
            row["guarded"] = {
                f: x["guarded_components"] for f, x in row.pop("sgs").items() if x["guarded_components"]
            }
    return dict(
        seconds=duration,
        reset_s=upload,
        starts=starts,
        lanes=all_results,
        max_abs_delta=peak.tolist(),
        common_host_span_s=max(
            0.0, min(a["end"] for a in all_results) - max(a["start"] for a in all_results)
        ),
    )


def run_width(lanes, states, ref, count, reverse):
    n = len(lanes)
    ensure_isolated(lanes)
    with Memory() as mem, ThreadPoolExecutor(n) as pool:
        halves = [batch(pool, lanes, states, ref, count, bool(reverse) ^ bool(i)) for i in range(2)]
    total = sum(b["seconds"] for b in halves)
    total_steps = n * count * 2
    return dict(
        width=n,
        batches=halves,
        seconds=total,
        steps=total_steps,
        steps_per_s=total_steps / total,
        per_step_ms=1000 * total / total_steps,
        rss_peak_bytes=mem.high,
        min_available_bytes=mem.low,
        logical_buffer_bytes=lanes[0].g.shared_bytes + n * lanes[0].g.private_bytes,
        read_s_per_lane=sum(l["read_s"] for b in halves for l in b["lanes"]) / n,
    )


def capacity(first, additional, available):
    # Allow extra host and driver working space in addition to the exact GPU buffers.
    return additional <= 0 or available >= RESERVE + additional * (first.private_bytes + 128 * 1024**2)


def summary(runs):
    rates = {}
    for run in runs:
        rates.setdefault(run["width"], []).append(run["steps_per_s"])
    baseline = stats.median(rates[1])
    result = []
    for n, values in sorted(rates.items()):
        rate = stats.median(values)
        result.append(
            dict(
                width=n,
                samples=len(values),
                steps_s=rate,
                speedup=rate / baseline,
                min_steps_s=min(values),
                max_steps_s=max(values),
                per_step_ms=1000 / rate,
                efficiency=rate / (baseline * n),
            )
        )
    return result


def ladder(template, states, control, max_width, count, rounds, save):
    ref = {r["step"]: r for r in control}
    lanes = [template]
    runs = []
    widths = [n for n in (1, 2, 4, 8) if n <= max_width]
    skipped = []
    try:
        for rnd in range(rounds):
            for n in widths if rnd % 2 == 0 else widths[::-1]:
                available = psutil.virtual_memory().available
                if not capacity(template.g, n - len(lanes), available):
                    skipped.extend(w for w in widths if w >= n)
                    print("Low memory · skipping widths", skipped)
                    widths = [w for w in widths if w < n]
                    break
                print(f"Round {rnd + 1}/{rounds} · {n} in flight · {2 * n * count} SIMPLE steps")
                while len(lanes) < n:
                    lanes.append(fork(template))
                run = run_width(lanes[:n], states, ref, count, rnd % 2)
                run["round"] = rnd + 1
                runs.append(run)
                save(dict(runs=runs, summary=summary(runs), skipped=skipped))
                print(
                    f"  {run['steps_per_s']:.2f} aggregate steps/s · {run['seconds']:.2f} s · "
                    f"{run['rss_peak_bytes'] / GIB:.2f} GiB peak sampled RSS · loads matched"
                )
                if run["min_available_bytes"] < GIB:
                    raise MemoryError(
                        "Less than 1 GiB available during test. Close other apps or lower --max-width."
                    )
        return dict(runs=runs, summary=summary(runs), skipped=skipped)
    finally:
        template.g.q.on_submitted_work_done_sync()
        for e in lanes[1:]:
            e.g.discard()
