"""Paired kernel timings. All tests operate on scratch outputs or restore the live fields."""

from statistics import median
from random import Random
from threading import Event, Thread
from lanes import np, F, now, restore
from driver import source, TUNABLE, WIDTHS, special, compile_op, dispatch
from compare import paired_step, one


def sizes(g):
    caps = g.d.limits
    limit = min(caps["max-compute-workgroup-size-x"], caps["max-compute-invocations-per-workgroup"])
    return [w for w in WIDTHS if w <= limit]


def time_ops(g, ops, repeat=1):
    enc = g.d.create_command_encoder()
    p = enc.begin_compute_pass()
    for _ in range(repeat):
        dispatch(p, ops)
    p.end()
    cmd = enc.finish()
    t = now()
    g.q.submit([cmd])
    g.q.on_submitted_work_done_sync()
    return 1000 * (now() - t) / repeat


def tournament(g, plans, rounds, repeat, verify):
    # Warm every pipeline and validate results before randomizing timed blocks.
    rng = Random(531)
    times = {k: [] for k in plans}
    for name, ops in plans.items():
        time_ops(g, ops)
        verify(name)
    g.q.on_submitted_work_done_sync()
    for _ in range(rounds):
        order = list(plans)
        rng.shuffle(order)
        for name in order:
            times[name].append(time_ops(g, plans[name], repeat))
    return {k: dict(ms=median(v), samples_ms=v) for k, v in times.items()}


def expect(x, y):
    if not np.isfinite(x).all() or not np.allclose(x, y, rtol=1e-5, atol=1e-7):
        raise ArithmeticError("Kernel mismatch or nonfinite value")


def largest(g, name):
    return max((desc for desc in g.catalog.values() if desc[0] == name), key=lambda desc: desc[1])


def tune(g, rounds, repeat):
    result = {}
    picks = {}
    for kernel in TUNABLE:
        _, n, *buf = largest(g, kernel)
        out = g.temp(g.buffers[buf[-1]].size // 4)
        buf[-1] = out
        plans = {128: [g.kernel(kernel, n, *buf)]}
        for w in sizes(g):
            if w != 128 and (n + w - 1) // w <= g.d.limits["max-compute-workgroups-per-dimension"]:
                plans[w] = [special(g, kernel, n, buf, w)]
        reference = []

        def check(w):
            x = g.read(out)
            if w == 128:
                reference.append(x)
            expect(x, reference[0])

        tests = tournament(g, plans, rounds, repeat, check)
        win = min(tests, key=lambda k: tests[k]["ms"])
        # Avoid trading a portable default for a marginal single-device win.
        if tests[win]["ms"] > 0.97 * tests[128]["ms"]:
            win = 128
        picks[kernel] = win
        result[kernel] = dict(items=int(n), widths=tests, selected=win)
        print(f"  {kernel:12} {n:9,d} rows · {win} threads")
    return picks, result


def pressure_input(g):
    _, n, *args = largest(g, "spmv")
    # Always exercise the actual solution, even if a direction vector has the same size.
    args[-2] = "x"
    return n, args


def fusion(g, rounds, repeat):
    n, b = pressure_input(g)
    b[-1] = g.temp(n)
    original = [g.kernel("spmv", n, *b), g.kernel("diff", n, "rhs", b[-1])]
    code = (
        source("spmv")
        .replace("@compute", "@group(0) @binding(6) var<storage,read> rhs:array<f32>;\n@compute")
        .replace("y[i] = value;", "y[i] = abs(rhs[i]-value);")
    )
    fused = compile_op(g, "fused_diff", code, n, 128, [*b, "rhs"])
    reference = []

    def check(tag):
        x = g.read(b[-1])
        if tag == "separate":
            reference.append(x)
        expect(x, reference[0])

    return tournament(g, {"separate": original, "fused": [fused]}, rounds, repeat, check)


def morton(xyz):
    extent = np.maximum(np.ptp(xyz, axis=0), 1.0e-18)
    bins = np.clip((xyz - xyz.min(axis=0)) / extent * 1023, 0, 1023).astype("uint32")
    key = np.zeros(len(bins), dtype="uint32")
    for j in range(10):
        for i in range(3):
            key |= ((bins[:, i] >> j) & 1) << (3 * j + i)
    return key


def reorder(off, col, w, order):
    n = len(order)
    inv = np.empty(n, np.int32)
    inv[order] = np.arange(n, dtype=np.int32)
    lengths = np.diff(off)[order]
    row = np.r_[0, np.cumsum(lengths)].astype(np.int32)
    indices = np.arange(len(col), dtype=np.int32) + np.repeat(off[order] - row[:-1], lengths)
    return row, inv[col[indices]], w[indices]


def locality(g, rounds, repeat, level=0):
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import reverse_cuthill_mckee, breadth_first_order

    n, b = pressure_input(g)
    cells = g.read("cell").reshape(-1, 4)
    xyz, vol = cells[:, :3], cells[:, 3]
    # Tuning creates a scratch binding on the same row offsets. Count each
    # multigrid matrix once, regardless of the number of output bindings.
    levels = {d[2]: d for d in g.catalog.values() if d[0] == "up"}
    up = sorted(levels.values(), key=lambda d: -d[1])
    for j in range(level):
        parent = g.read(up[j][6], np.int32)
        volume = np.bincount(parent, weights=vol)
        xyz = np.column_stack([np.bincount(parent, weights=vol * v) / volume for v in xyz.T])
        vol = volume
    if level:
        _, n, offset, indices, weights, inv, _, rhs, _, _ = up[level]
        ground = next(d[4] for d in g.catalog.values() if d[0] == "inverse" and d[2] == offset)
        b = [offset, indices, weights, ground, rhs]
    off, col = [g.read(k, np.int32) for k in b[:2]]
    w, ground, x = [g.read(k) for k in b[2:5]]
    if len(xyz) != n or not np.isfinite(xyz).all():
        raise ValueError("Multigrid centroid mismatch")
    graph = csr_matrix((w, col, off), shape=(n, n))
    natural = np.arange(n, dtype=np.int32)
    start = now()
    keys = morton(xyz)
    orders = {
        "original": natural,
        "morton": np.argsort(keys, kind="stable"),
        "spatial_blocks": np.argsort(keys >> 18, kind="stable"),
        "rcm": reverse_cuthill_mckee(graph, symmetric_mode=True),
    }
    bfs = breadth_first_order(graph, 0, directed=True, return_predecessors=False)
    orders["graph_bfs"] = np.r_[bfs, np.setdiff1d(natural, bfs, assume_unique=True)]
    order_s = now() - start
    y = g.temp(n)
    plans = {}
    for tag, order in orders.items():
        arrays = (*reorder(off, col, w, order), ground[order], x[order])
        plans[tag] = [g.kernel("spmv", n, *(g.temp(a) for a in arrays), y)]
    result = []

    def verify(tag):
        v = g.read(y)
        if not result:
            result.append(v)
        expect(v, result[0][orders[tag]])

    data = tournament(g, plans, rounds, repeat, verify)
    # Algorithmic traffic, counting a neighbour load per directed edge.
    logical = 4 * ((n + 1) + 3 * len(col) + 3 * n)
    for row in data.values():
        row["logical_GB_s"] = logical * 1e-6 / row["ms"]
    return dict(rows=int(n), edges=len(col), ordering_s=order_s, results=data)


def pace(e, states, ref, mode, origin):
    from time import sleep

    g = e.g
    gaps = [0, 1, 5, 10, 20, 50, 100, 250] if mode == "full" else [0, 10, 100] if mode == "quick" else [0, 1]
    out = []
    rng = Random(531)
    for epoch in range(dict(full=8, quick=3, smoke=1)[mode]):
        rng.shuffle(gaps)
        for delay in gaps:
            restore(g, states[241])
            g.q.on_submitted_work_done_sync()
            g.start_trace(origin, bool(g.period))
            g.step_id = 241
            begin = now()
            if delay:
                sleep(delay / 1000)
            start = now()
            row = one(e, 241, False)
            elapsed = now() - start
            data = g.finish_trace(elapsed)
            paired_step(row, ref[241])
            passes = [v for v in data["events"] if v["call"] == "submit"]
            out.append(
                dict(
                    epoch=epoch,
                    pause_ms=delay,
                    start_ms=(start - origin) * 1000,
                    wall_ms=1000 * elapsed,
                    with_pause_ms=1000 * (start - begin + elapsed),
                    gpu_ms=sum(v["gpu_ms"] for v in passes) if g.period and not data["warning"] else None,
                    warning=data["warning"],
                    dispatches=row["dispatches"],
                )
            )
    return out


def memory(g, rounds, repeat, mode):
    n = 2 ** (20 if mode == "smoke" else 22)
    rng = np.random.default_rng(531)
    x = rng.uniform(0.1, 0.8, n).astype(F)
    ix = rng.permutation(n).astype(np.uint32)
    a, j, b = g.temp(x), g.temp(ix), g.temp(n)
    plans = {}
    for tag, body in [
        ("copy", "y[i]=x[i];"),
        ("gather", "y[i]=x[idx[i]];"),
        (
            "math",
            "var s=vec4f(x[i]); for(var k=0u;k<64u;k++){s=fma(s,vec4f(.99,.98,.97,.96),vec4f(.005));} y[i]=dot(s,vec4f(.25));",
        ),
    ]:
        text = (
            """@group(0) @binding(0) var<storage,read> x:array<f32>;
        @group(0) @binding(1) var<storage,read_write> y:array<f32>;
        @group(0) @binding(2) var<storage,read> idx:array<u32>;
        @compute @workgroup_size(128) fn main(@builtin(global_invocation_id) gid:vec3u){
        let i=gid.x; if i>=arrayLength(&y){return;} """
            + body
            + "}"
        )
        plans[tag] = [compile_op(g, "test_" + tag, text, n, 128, [a, b, j] if tag == "gather" else [a, b])]

    def verify(tag):
        actual = g.read(b)
        if tag == "math":
            p = np.array([0.99, 0.98, 0.97, 0.96])
            expect(actual, (x * np.mean(p**64) + 0.005 * np.mean((1 - p**64) / (1 - p))).astype(F))
        else:
            expect(actual, x if tag == "copy" else x[ix])

    results = tournament(g, plans, rounds, repeat, verify)
    stop = Event()
    ready = Event()
    dest = np.empty_like(x)

    def load():
        while not stop.is_set():
            np.copyto(dest, x)
            ready.set()

    thread = Thread(target=load)
    thread.start()
    try:
        if not ready.wait(5):
            raise RuntimeError("CPU contention test failed")
        results["copy_busy"] = tournament(g, {"copy": plans["copy"]}, rounds, repeat, verify)["copy"]
    finally:
        stop.set()
        thread.join()
    for tag, nbytes in [("copy", 8), ("gather", 12), ("copy_busy", 8)]:
        results[tag]["logical_GB_s"] = n * nbytes * 1e-6 / results[tag]["ms"]
    results["math"]["nominal_GFLOP_s"] = 512 * n * 1e-6 / results["math"]["ms"]
    return results


def reduction(g, rounds, repeat):
    # Changing the reduction tree can change FP32 branch decisions. This is a
    # stand-alone dot study, excluded from live profile application.
    n = g.buffers["x"].size // 4
    x = g.read("x")
    ref = float(x.astype(float) @ x.astype(float))
    plans = {}
    outputs = {}
    for width in sizes(g):
        text = (
            source("tiled")
            .replace("128", str(width))
            .replace("1024u", str(8 * width) + "u")
            .replace("stride = 64u", "stride = " + str(width // 2) + "u")
        )
        plans[width] = []
        a = b = "x"
        length = n
        while length > 1:
            lanes = (length + 7) // 8
            length = (lanes + width - 1) // width
            dest = g.temp(length)
            plans[width].append(compile_op(g, "dot_" + str(width), text, lanes, width, [a, b, dest]))
            a, b = dest, g.temp(np.ones(length, F))
        outputs[width] = a

    def verify(width):
        if not np.isclose(g.read(outputs[width])[0], ref, rtol=1e-5, atol=1e-12):
            raise ArithmeticError("Reduction mismatch")

    return tournament(g, plans, rounds, repeat, verify)
