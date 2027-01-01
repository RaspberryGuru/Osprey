"""Controlled pressure workloads and a live Morton-ordered fine SpMV."""

import hashlib
from copy import copy
from pathlib import Path
from statistics import median

from driver import compile_op
from lanes import now, np
from probes import morton, reorder, time_ops


def fixed_probe(engine, repeats):
    """Same row work and exactly representable manufactured input on both hosts.
    All writes target transient arrays, overwritten by the next full SIMPLE step.
    """
    g, p = engine.g, engine.pcg
    result = {}
    cycle = p.blocks[1]
    for tag in ("down", "up", "spmv"):
        ops = [op for op in cycle if g.catalog[id(op[1])][0] == tag]
        if tag == "spmv":
            ops = ops[:1]
        h = hashlib.sha256()
        for op in ops:
            _, n, off, col, w, *tail = g.catalog[id(op[1])]

            def fill(key, x):
                count = g.buffers[key].size // 4
                a = (
                    np.full(count, x, np.float32)
                    if x is not None
                    else ((np.arange(count) % 31 + 1) / 32).astype(np.float32)
                )
                h.update(a.tobytes())
                g.write(key, a)

            fill(w, 1 / 1024)
            fill(tail[0], 1.0)
            if tag == "down":
                fill(tail[3], None)
            elif tag == "up":
                fill(tail[2], None)
                fill(tail[3], None)
            else:
                fill(tail[1], None)
        # For up the coarsest correction is propagated through all grids in order.
        time_ops(g, ops, 1)
        dest = g.catalog[id(ops[-1][1])][-1]
        y = g.read(dest)
        if not np.isfinite(y).all() or not np.any(y):
            raise ArithmeticError("Invalid fixed " + tag)
        times = [time_ops(g, ops, 3) for _ in range(repeats)]
        if not np.array_equal(y, g.read(dest)):
            raise ArithmeticError("Unstable fixed " + tag)
        result[tag] = dict(
            calls=len(ops),
            input_sha256=h.hexdigest(),
            output_sum=float(y.sum(dtype=float)),
            ms=median(times),
            samples_ms=times,
        )
    return result


def spatial(engine):
    """Duplicate only the fine sparse matrix. Keep all PCG vector reductions in
    original order. Gather p into Morton order and scatter A p back, on GPU."""
    g = engine.g
    e = copy(engine)
    p = e.pcg = copy(engine.pcg)
    t = now()

    def desc(op):
        return g.catalog[id(op[1])]

    _, n, off, col, w, ground, _, _ = desc(next(op for op in p.restart if desc(op)[0] == "spmv"))
    xyz = g.read("cell").reshape(-1, 4)[:, :3]
    order = np.argsort(morton(xyz), kind="stable").astype(np.int32)
    idx = next(d[2] for d in g.catalog.values() if d[0] == "refresh" and d[-1] == w)
    off2, col2, idx2 = [
        g.temp(v)
        for v in reorder(g.read(off, np.int32), g.read(col, np.int32), g.read(idx, np.int32), order)
    ]
    mapping = g.temp(order)
    w2 = g.temp(g.buffers[w].size // 4)
    x2 = g.temp(n)
    code = Path(__file__).with_name("ordered.wgsl").read_text()

    def convert(seq):
        out = []
        for op in seq:
            d = desc(op)
            if d[0] == "spmv":
                if tuple(d[2:6]) != (off, col, w, ground):
                    raise ValueError("Unrecognized fine matrix")
                x, y = d[-2:]
                out.extend(
                    [
                        g.kernel("refresh", n, mapping, x, x2),
                        compile_op(
                            g, "ordered", code, n, 128, [off2, col2, w2, ground, x2, y, mapping]
                        ),
                    ]
                )
            else:
                out.append(op)
        return out

    p.refresh = [g.kernel("refresh", g.buffers[w].size // 4, idx2, "upper", w2)] + convert(
        p.refresh
    )
    p.restart = convert(p.restart)
    p.blocks = {k: convert(seq) for k, seq in p.blocks.items()}
    g.q.on_submitted_work_done_sync()
    return e, dict(
        build_seconds=now() - t,
        order_sha256=hashlib.sha256(order.tobytes()).hexdigest(),
        extra_bytes=sum(g.buffers[k].size for k in (mapping, x2, w2, off2, col2, idx2)),
    )
