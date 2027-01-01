"""Use the existing SIMPLE driver, swapping only independent per-row GPU kernels."""

from lanes import F, now
from native import ROOT, BASE
from trace_queue import TraceLane, PassTimes

TUNABLE = ("spmv", "gradient", "down", "up", "momentum", "inverse", "gather_sum")
WIDTHS = (32, 64, 128, 256, 512)


def source(name):
    path = ROOT / "kernels" / (name + ".wgsl")
    if not path.exists():
        path = BASE / "shaders" / path.name
    return path.read_text().replace("// common", (ROOT / "kernels/common.wgsl").read_text())


def compile_op(g, tag, code, n, width, buffers):
    if tag not in g.pipelines:
        module = g.d.create_shader_module(label=tag, code=code)
        g.pipelines[tag] = g.d.create_compute_pipeline(
            label=tag, layout="auto", compute=dict(module=module, entry_point="main")
        )
    pipe, group, _ = g.kernel(tag, n, *buffers)
    return pipe, group, (n + width - 1) // width


def special(g, name, n, buffers, width):
    if name not in TUNABLE or width not in WIDTHS:
        raise ValueError("Unsupported kernel specialization")
    text = source(name)
    if text.count("@workgroup_size(128)") != 1 or "var<workgroup>" in text:
        raise ValueError(name)
    return compile_op(
        g,
        f"{name}_{width}",
        text.replace("@workgroup_size(128)", f"@workgroup_size({width})"),
        n,
        width,
        buffers,
    )


def dispatch(p, ops):
    for pipeline, group, count in ops:
        p.set_pipeline(pipeline)
        p.set_bind_group(0, group)
        p.dispatch_workgroups(count)


class StudyLane(TraceLane):
    """A lane either runs immediately or yields at a host data dependency."""

    def __init__(self, source):
        super().__init__(source)
        self.replacements = {}
        self.coordinator = None
        self.detail = None

    def tune(self, widths):
        self.replacements = {}
        for key, (name, n, *buf) in list(self.catalog.items()):
            if name in TUNABLE and widths.get(name, 128) != 128:
                self.replacements[key] = special(self, name, n, buf, widths[name])

    def run(self, ops):
        if self.replacements:
            ops = [self.replacements.get(id(op[1]), op) for op in ops]
        if self.coordinator:
            self.commands.append(("run", ops))
            return
        super().run(ops)

    def write(self, name, array):
        if self.coordinator:
            self.commands.append(("write", (name, array.copy())))
            return
        super().write(name, array)

    def read(self, name, dtype=F):
        if self.coordinator and name not in self.load_group:
            if dtype != F:
                raise ValueError("Expected float32 read")
            return self.coordinator.request(self, [name])[0]
        return super().read(name, dtype)

    def packed(self, names, tag):
        if self.coordinator:
            return self.coordinator.request(self, names)
        return super().packed(names, tag)

    def submit_compute(self, ops):
        # Split pressure dispatches only in the instrumented pass. Normal step timing
        # uses the original command groups. Query results are read after the step.
        first = self.catalog[id(ops[0][1])][0]
        if self.detail is None or first not in ("predict", "refresh", "down", "spmv"):
            return super().submit_compute(ops)
        timer, rows = self.detail
        enc = self.d.create_command_encoder()
        for op in ops:
            name, n, *_ = self.catalog[id(op[1])]
            rows.append((name, n))
            p = enc.begin_compute_pass(timestamp_writes=timer.reserve())
            dispatch(p, [op])
            p.end()
        self.q.submit([enc.finish()])
        self.submits += 1


def pressure_detail(e, state, ref):
    from compare import paired_step, one
    from lanes import restore

    g = e.g
    if not g.period:
        return dict(available=False, reason="GPU timestamps unavailable")
    restore(g, state)
    g.q.on_submitted_work_done_sync()
    timer = PassTimes(g.d)
    rows = []
    try:
        t = now()
        g.detail = timer, rows
        row = one(e, 241, False)
        paired_step(row, ref[241])
        try:
            times = timer.read(g.period, now() - t)
        except ValueError as ex:
            return dict(available=False, reason=str(ex))
        if len(times) != len(rows):
            raise ValueError("Incomplete pressure trace")
        grouped = {}
        for (name, n), ms in zip(rows, times):
            item = grouped.setdefault((name, n), dict(kernel=name, items=int(n), calls=0, total_ms=0.0))
            item["total_ms"] += ms
            item["calls"] += 1
        return dict(
            available=True,
            cycles=row["pressure"]["cycles"],
            dispatches=len(times),
            groups=sorted(grouped.values(), key=lambda x: -x["total_ms"]),
        )
    finally:
        g.detail = None
        timer.close()
