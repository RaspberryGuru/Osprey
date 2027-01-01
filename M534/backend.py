"""M5.34 GPU command planning, with a stock M5.33 execution path."""

import sys
from pathlib import Path
import os

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "M529"))
from compare import configure, one, paired_step
from lanes import (
    BASE,
    bench,
    bindings as bindings,
    engine,
    now as now,
    np,
    restore,
    snapshot,
    solve,
)
from accelerated import variant
from queue_profile import ProfileLane


class SolverLane(ProfileLane):
    optimized = False

    def shader(self, name, size, *buffers):
        key = "m534_" + name
        if key not in self.pipelines:
            code = (HERE / "shaders" / (name + ".wgsl")).read_text()
            common = (HERE.parent / "M528/kernels/common.wgsl").read_text()
            mod = self.d.create_shader_module(label=key, code=code.replace("// common", common))
            self.pipelines[key] = self.d.create_compute_pipeline(
                label=key, layout="auto", compute=dict(module=mod, entry_point="main")
            )
        return super().kernel(key, size, *buffers)

    def buf(self, name, values):
        if name == "edge" and "packed" not in self.buffers:
            # One face index + orientation and boundary flags for assembly.
            x, f, rev, patch = values.T
            if f.max() >= 1 << 29:
                raise ValueError("Face index overflow")
            super().buf("packed", (f << 2) | rev | ((patch != 0).astype(np.int32) << 1))
            # Internal rows keep the stock summation order and drop all ghosts.
            use = patch == 0
            prefix = np.empty(len(use) + 1, np.int32)
            prefix[0] = 0
            np.cumsum(use, out=prefix[1:])
            super().buf("inner_off", prefix[self.host_off])
            super().buf("inner", np.column_stack((x[use], 4 * f[use] + 2 + rev[use])))
        if name == "off":
            self.host_off = values
        return super().buf(name, values)

    def kernel(self, name, n, *b):
        if self.optimized:
            if name in ("sweep", "residual", "predict"):
                field = b[5] if name == "residual" else b[-1]
                op = (
                    "compact_predict"
                    if name == "predict"
                    else name + ("3" if field == "u" else "1")
                )
                return self.shader(op, n, "inner_off", "inner", *b[2:])
            if name in ("momentum", "scalar"):
                return self.shader("compact_" + name, n, "off", "packed", *b[2:])
            if name == "mass":
                return self.shader("mass_relax", n, *b, "x", "p")
            if name == "viscosity":
                return self.shader("visc_bound", n, *b, "err")
            if name == "relax" or (name == "bound" and b[-1] == "k"):
                return None
        return super().kernel(name, n, *b)

    def run(self, ops):
        if self.optimized:
            ops = [op for op in ops if op is not None]
        super().run(ops)

    def release(self):
        super().release()
        self.optimized = False
        self.catalog.clear()
        self.static.clear()
        self.tags.clear()
        self.load_group = ()
        self.pending_loads.clear()
        self.serial = 0


def transfers(g, blocks):
    # Precompute gathered values only on the large levels. Scratch is private
    # to each grid size and overwritten before every use in every cycle.
    scratch = {}

    def expand(op):
        name, n, *b = g.catalog[id(op[1])]
        if name not in ("down", "up"):
            return [op]
        off, col, w, inv, link, other, last, dst = b
        cells = g.buffers[inv].size // 4
        if cells < 32768:
            return [op]
        if inv not in scratch:
            scratch[inv] = g.temp(cells)
        tmp = scratch[inv]
        if name == "down":
            return [
                g.shader("scale", cells, inv, last, tmp),
                g.shader("restrict_sum", n, off, col, w, tmp, link, other, last, dst),
            ]
        return [
            g.shader("interpolate", cells, inv, link, other, last, tmp),
            g.shader("smooth", n, off, col, w, inv, tmp, other, dst),
        ]

    return {k: [a for op in seq for a in expand(op)] for k, seq in blocks.items()}


def activate(e, split=True):
    g = e.g
    g.optimized = True
    if split:
        e.pcg.blocks = transfers(g, e.pcg.blocks)
    e.sweeps = {
        field: [g.kernel(*g.catalog[id(op[1])]) for op in seq] for field, seq in e.sweeps.items()
    }


def unpack(root):
    old = Path.cwd()
    try:
        os.chdir(BASE)
        bench.unpack(root)
    finally:
        os.chdir(old)


class Connectivity:
    """Reuse only invariant addressing and coloring, checked by exact array equality."""

    key = None
    hits = 0

    def __call__(self, sim, pool):
        m = sim.m
        arrays = (m.owner, m.neighbour, m.patch)
        if self.key is None:
            self.key = tuple(v.copy() for v in arrays)
            self.jobs = (pool.submit(engine.topology, m), pool.submit(engine.coloring, sim))
        elif not all(np.array_equal(a, b) for a, b in zip(arrays, self.key)):
            raise ValueError("Connectivity changed within generation")
        else:
            self.hits += 1
        return self.jobs


def create(g, sim, pool, connectivity=None):
    base = engine.Engine(g, sim, pool, connectivity)
    base.wall.result()
    initial = snapshot(sim, base.fields)
    # A cold step builds a fresh mesh-specific preconditioner before timing.
    if not base.step(True)["pressure"]["converged"]:
        raise ArithmeticError("Pressure setup")
    g.label(base)
    e = variant(base)
    configure(e, True)
    restore(g, initial)
    return e, initial


def control(g, lib, folder, pool, full, mode="optimized"):
    sim = solve.Simple(lib, folder)
    e, initial = create(g, sim, pool)
    old = Path.cwd()
    try:
        os.chdir(BASE)
        bench.restart(sim)
    finally:
        os.chdir(old)
    states = {1: initial, 241: snapshot(sim, e.fields)}
    refs = {}
    stock = (e.pcg.blocks, e.sweeps)
    for label in ["stock", "optimized"]:
        if label == "optimized" and mode != "stock":
            activate(e, mode == "optimized")
        samples = []
        for i, state in states.items():
            restore(g, state)
            for j in range(i, i + 4):
                row = one(e, j, j in (i, i + 3))
                if label == "stock":
                    refs[j] = row
                else:
                    paired_step(row, refs[j])
                samples.append(row)
            print(label, i, "to", j, "passed", flush=True)
        check = bench.audit(samples, False)
        if check["status"] != "SAMPLE_OK":
            raise ArithmeticError(str(check))
    report = dict(sample=check, paired_steps=len(refs))
    if full:
        steps = 320
        versions = {"stock": stock, "trial": (e.pcg.blocks, e.sweeps)}
        report["paired_seconds"] = {"stock": [], "trial": []}
        for label in ("stock", "trial", "trial", "stock"):
            e.pcg.blocks, e.sweeps = versions[label]
            g.optimized = label == "trial" and mode != "stock"
            total = 0.0
            for i, state in states.items():
                restore(g, state)
                g.q.on_submitted_work_done_sync()
                for j in range(i, i + 4):
                    row = one(e, j, False)
                    paired_step(row, refs[j])
                    total += row["wall"]
            report["paired_seconds"][label].append(total)
        e.pcg.blocks, e.sweeps = versions["trial"]
        g.optimized = mode != "stock"
        restore(g, initial)
        rows = []
        for i in range(1, steps + 1):
            row = one(e, i, i in (1, 4, 80, 160, 240, 320))
            rows.append(row)
            if i % 40 == 0:
                print("OpenFOAM reference", i, "/", steps, flush=True)
        report["audit"] = bench.audit(rows, True)
        if report["audit"]["status"] != "SCREEN_PASS":
            raise ArithmeticError(str(report["audit"]))
        report["solver_seconds"] = sum(r["wall"] for r in rows)
    return report
