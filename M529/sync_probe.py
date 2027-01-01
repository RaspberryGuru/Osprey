"""Matched dispatch replays isolate the timing cost of waiting for readbacks.

A tape is valid only for its exact starting fields and one measured iteration.
No tape decisions are used anywhere in the live concurrency trials.
"""

from collections import Counter
import statistics as stats
from lanes import np, now, restore, wgpu
from scaling import check_step, summarize_reads


def record(e, state, ref):
    g = e.g
    restore(g, state)
    g.q.on_submitted_work_done_sync()
    g.clear_stats()
    g.meter = True
    tape = g.capture = []
    try:
        row = e.step()
        row["step"] = ref["step"]
        check_step(row, ref)
    finally:
        g.meter = False
        g.capture = None
    return tape, dict(
        step=row["step"],
        seconds=row["wall"],
        readbacks=summarize_reads(g.reads),
        read_s=sum(x[2] for x in g.reads),
        dispatches=g.dispatches,
        submits=g.submits,
        pressure_s=row["stages_s"]["pressure"],
    )


def pressure_range(g, tape):
    # Match M528's pressure timer from the predictor through the final PCG check.
    start = next(
        i
        for i, (kind, ops, _) in enumerate(tape)
        if kind == "run" and g.catalog[id(ops[0][1])][0] == "predict"
    )
    end = (
        max(i for i, (kind, name, _) in enumerate(tape) if kind == "read" and g.tags[name] == "pressure")
        + 1
    )
    if any(
        g.tags[name] not in ("coarse", "normalization", "pressure")
        for kind, name, _ in tape[start:end]
        if kind == "read"
    ):
        raise ValueError("Unexpected operator in pressure range")
    return start, end


def idle_reads(g, tape, repeats):
    # Same blocking API, sizes and result conversion as the live solver, with
    # no solver dispatches pending. A calibration, not a time to subtract.
    counts = Counter()
    sizes = {}
    for kind, name, arr in tape:
        if kind == "read":
            counts[arr.nbytes] += 1
            sizes[arr.nbytes] = name
    result = []
    for size, name in sorted(sizes.items()):
        g.q.on_submitted_work_done_sync()
        g.read(name)
        times = []
        for _ in range(repeats):
            t = now()
            g.read(name)
            times.append(1e6 * (now() - t))
        result.append(
            dict(
                bytes=size,
                count_per_step=counts[size],
                median_us=stats.median(times),
                p95_us=float(np.percentile(times, 95)),
            )
        )
    return result


def complete_read(item):
    buf, promise, expected = item
    promise.sync_wait()
    try:
        value = np.frombuffer(buf.read_mapped(), dtype=expected.dtype).copy()
    finally:
        buf.unmap()
    return value, expected


def replay(g, state, tape, staging, defer, scope):
    restore(g, state)
    start, end = scope
    # Reconstruct all upstream inputs outside a pressure-only timer.
    for kind, name, arr in tape[:start]:
        if kind == "write":
            g.write(name, arr)
        if kind == "run":
            g.run(name)
    g.q.on_submitted_work_done_sync()
    pending = []
    results = []
    waits = 0.0
    began = now()
    for i in range(start, end):
        kind, name, arr = tape[i]
        if kind == "write":
            g.write(name, arr)
        elif kind == "run":
            g.run(name)
        elif kind == "read":
            # Every control value is copied at its original point. Separately
            # mapped buffers prevent an overwrite when consumption is delayed.
            buf = staging[i]
            enc = g.d.create_command_encoder()
            enc.copy_buffer_to_buffer(g.buffers[name], 0, buf, 0, arr.nbytes)
            g.q.submit([enc.finish()])
            item = (buf, buf.map_async(wgpu.MapMode.READ), arr)
            if defer:
                pending.append(item)
            else:
                t = now()
                results.append(complete_read(item))
                waits += now() - t
        else:
            raise ValueError(kind)
    t = now()
    for item in pending:
        results.append(complete_read(item))
    waits += now() - t
    elapsed = now() - began
    if not results or tape[end - 1][0] != "read":
        raise ValueError("Replay must end with a read")
    for j, (actual, expected) in enumerate(results):
        if not np.array_equal(actual, expected) or not np.isfinite(actual).all():
            raise ArithmeticError(f"Tape read {j} mismatched. Rejecting synchronization comparison.")
    return dict(seconds=elapsed, wait_s=waits, reads=len(results))


def estimate(pairs):
    delta = [1000 * (p["immediate"]["seconds"] - p["deferred"]["seconds"]) for p in pairs]
    ratio = [100 * (1 - p["deferred"]["seconds"] / p["immediate"]["seconds"]) for p in pairs]
    return dict(
        median_delta_ms=stats.median(delta),
        min_delta_ms=min(delta),
        max_delta_ms=max(delta),
        median_delta_pct=stats.median(ratio),
        positive_pairs=sum(x > 0 for x in delta),
        pairs=len(delta),
    )


def paired(g, state, tape, repeats):
    scopes = {"step": (0, len(tape)), "pressure": pressure_range(g, tape)}
    staging = {}
    results = {}
    try:
        for i, (kind, name, arr) in enumerate(tape):
            if kind == "read":
                staging[i] = g.d.create_buffer(
                    size=arr.nbytes, usage=wgpu.BufferUsage.MAP_READ | wgpu.BufferUsage.COPY_DST
                )
        for label, scope in scopes.items():
            pairs = []
            for j in range(repeats):
                order = ["immediate", "deferred"][:: 1 if j % 2 == 0 else -1]
                trial = dict(order=order)
                for mode in order:
                    trial[mode] = replay(g, state, tape, staging, mode == "deferred", scope)
                pairs.append(trial)
            results[label] = dict(samples=pairs, estimate=estimate(pairs))
    finally:
        g.q.on_submitted_work_done_sync()
        for b in staging.values():
            b.destroy()
    return results


def measure(e, states, control, repeats, save):
    ref = {row["step"]: row for row in control}
    result = []
    for step, state in states.items():
        print(f"Synchronization · step {step} · {repeats} pairs per scope")
        tape, live = record(e, state, ref[step])
        idle = idle_reads(e.g, tape, 24)
        profiles = paired(e.g, state, tape, repeats)
        entry = dict(live=live, idle=idle, **profiles)
        result.append(entry)
        save(result)
        print(
            f"  All reads matched · median immediate minus deferred · "
            f"whole {profiles['step']['estimate']['median_delta_ms']:+.2f} ms · "
            f"pressure {profiles['pressure']['estimate']['median_delta_ms']:+.2f} ms"
        )
    return result
