"""Private live SIMPLE lanes on a single native device and command queue."""

from copy import copy
from pathlib import Path
from time import perf_counter as now
from threading import Lock
from types import SimpleNamespace
import os
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "M528"))
from native import BASE, GPU, F, np
import wgpu as wgpu
import bindings, solve, engine

# Resolve the sibling benchmark's relative data paths just for the import.
previous = Path.cwd()
try:
    os.chdir(BASE)
    import bench
finally:
    os.chdir(previous)

FIXED = {"off", "edge", "links", "cell", "face", "y", "src", "reference"}


class Lane(GPU):
    def __init__(self, software=False, source=None):
        if source is None:
            super().__init__(software)
            self.encoder_lock = Lock()
        else:
            self.info, self.d, self.q = source.info, source.d, source.q
            self.pipelines = source.pipelines
            self.encoder_lock = source.encoder_lock
            self.serial = source.serial
            self.groups = {}
            self.buffers = {}
        self.static = set()
        self.catalog = {}
        self.capture = None
        self.tags = {}
        self.meter = False
        self.clear_stats()

    def clear_stats(self):
        self.upload = self.download = self.submits = 0
        self.reads = []
        self.dispatches = 0
        self.encoder_s = self.write_s = self.lock_s = 0.0

    def buf(self, name, values):
        result = super().buf(name, values)
        # M528 only initializes temporary arrays for colour indices,
        # transfer maps, sparse connectivity and constant vectors of ones.
        if name in FIXED or (name.startswith("tmp") and isinstance(values, np.ndarray)):
            self.static.add(name)
        return result

    def write(self, name, array):
        if name in self.static:
            raise ValueError("Tried to change shared data " + name)
        if self.capture is not None:
            self.capture.append(("write", name, array.copy()))
        t = now()
        super().write(name, array)
        self.write_s += now() - t

    def kernel(self, name, n, *buffers):
        op = super().kernel(name, n, *buffers)
        self.catalog[id(op[1])] = (name, n, *buffers)
        return op

    def run(self, ops):
        if self.capture is not None:
            self.capture.append(("run", tuple(ops), None))
        # Serialize Python encoding, never hold this lock during a readback.
        # This avoids CFFI threads fighting over Python on each dispatch.
        start = now()
        with self.encoder_lock:
            t = now()
            self.submit_compute(ops)
            self.encoder_s += now() - t
            self.lock_s += t - start
        self.dispatches += len(ops)

    def submit_compute(self, ops):
        super().run(ops)

    def read(self, name, dtype=F):
        t = now()
        arr = super().read(name, dtype)
        if self.meter:
            self.reads.append((self.tags[name], arr.nbytes, now() - t))
        if self.capture is not None:
            self.capture.append(("read", name, arr.copy()))
        return arr

    def label(self, e):
        p = e.pcg
        self.tags = {
            e.res: "transport",
            p.src: "coarse",
            p.bd: "coarse",
            p.norm: "normalization",
            p.err: "normalization",
            p.summary: "pressure",
            p.continuity: "loads",
            **{v: "loads" for v in e.forces},
        }

    def discard(self):
        self.groups.clear()
        self.catalog.clear()
        for name, b in self.buffers.items():
            if name not in self.static:
                b.destroy()
        self.buffers.clear()

    @property
    def private_bytes(self):
        return sum(b.size for k, b in self.buffers.items() if k not in self.static)

    @property
    def shared_bytes(self):
        return sum(self.buffers[k].size for k in self.static)


def fork(template):
    """Rebind precompiled operation lists. No solution values copied from a running lane."""
    old = template.g
    g = type(old)(source=old)
    try:
        for name, b in old.buffers.items():
            if name in old.static:
                g.buffers[name] = b
                g.static.add(name)
            else:
                g.buf(name, b.size // 4)

        def remap(seq):
            ops = []
            for _, group, size in seq:
                op = g.kernel(*old.catalog[id(group)])
                if op[2] != size:
                    raise ValueError("Dispatch shape mismatch")
                ops.append(op)
            return ops

        # Only mesh sizes are needed by uninstrumented M528 step(). Host-side
        # gradient and pressure audit workspaces stay in the serial control.
        e = copy(template)
        e.g = g
        e.sim = SimpleNamespace(m=template.sim.m)
        e.sweeps = {name: remap(seq) for name, seq in template.sweeps.items()}
        e.sum, e.loads = remap(template.sum), remap(template.loads)
        p = e.pcg = copy(template.pcg)
        p.g = g
        cpu = template.pcg.cpu
        last = cpu.levels[-1]
        p.cpu = SimpleNamespace(
            call=cpu.call,
            factor=np.empty_like(cpu.factor),
            levels=[SimpleNamespace(off=last.off, col=last.col)],
        )
        p.refresh, p.restart, p.mass = map(remap, (p.refresh, p.restart, p.mass))
        p.blocks = {k: remap(v) for k, v in p.blocks.items()}
        # Bind all remaining dynamic operators ahead of timing.
        for descriptor in old.catalog.values():
            g.kernel(*descriptor)
        g.label(e)
        return e
    except BaseException:
        g.discard()
        raise


def ensure_isolated(lanes):
    first = lanes[0].g
    if len({id(e.pcg.cpu.factor) for e in lanes}) != len(lanes):
        raise ValueError("Shared factor scratch")
    for key in first.buffers:
        count = len({id(e.g.buffers[key]) for e in lanes})
        if count != (1 if key in first.static else len(lanes)):
            raise ValueError("Buffer isolation failure " + key)


def snapshot(sim, fields):
    flow = np.zeros((sim.m.nf, 4), F)
    flow[:, 0] = sim.phi
    return dict(flow=flow, **{name: getattr(sim, name).copy() for name in fields})


def restore(g, state):
    for name, values in state.items():
        g.write(name, values)


def prepare(g, lib, root, pool):
    # All M527 file access occurs on the main thread before timed workers start.
    previous = Path.cwd()
    try:
        os.chdir(BASE)
        bench.unpack(root)
        s = solve.Simple(bindings.Library(lib), root)
        e = engine.Engine(g, s, pool)
        e.wall.result()
        states = {1: snapshot(s, e.fields)}
        warm = e.step(True)
        if not warm["pressure"]["converged"]:
            raise ArithmeticError("First pressure solve failed")
        g.label(e)
        bench.restart(s)
        states[241] = snapshot(s, e.fields)
        return e, states
    finally:
        os.chdir(previous)
