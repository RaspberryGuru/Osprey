"""Wall time in host API calls. Queue backpressure can appear in any of these."""

from collections import defaultdict
from lanes import Lane, HERE, F, now, np, wgpu


class ProfileLane(Lane):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.staging = {}
        self.load_group = ()
        self.pending_loads = {}

    def clear_stats(self):
        super().clear_stats()
        self.api = defaultdict(float)
        self.peak = defaultdict(float)
        self.calls = defaultdict(int)

    def mark(self, name, start):
        t = now()
        duration = t - start
        self.api[name] += duration
        self.peak[name] = max(self.peak[name], duration)
        self.calls[name] += 1
        return now()

    def begin_pass(self, enc):
        return enc.begin_compute_pass()

    def submit_compute(self, ops):
        t = now()
        enc = self.d.create_command_encoder()
        p = self.begin_pass(enc)
        t = self.mark("create", t)
        for pipeline, group, count in ops:
            p.set_pipeline(pipeline)
            p.set_bind_group(0, group)
            p.dispatch_workgroups(count)
        p.end()
        t = self.mark("record", t)
        cmd = enc.finish()
        t = self.mark("finish", t)
        self.q.submit([cmd])
        self.mark("submit", t)
        self.submits += 1

    def install(self, name):
        if name not in self.pipelines:
            src = (HERE / "kernels" / (name + ".wgsl")).read_text()
            module = self.d.create_shader_module(code=src)
            self.pipelines[name] = self.d.create_compute_pipeline(
                layout="auto", compute=dict(module=module, entry_point="main")
            )

    def packed(self, names, tag):
        """One mapping for multiple independent buffers sampled at the same point."""
        buffers = [self.buffers[name] for name in names]
        size = sum(b.size for b in buffers)
        if size not in self.staging:
            self.staging[size] = self.d.create_buffer(
                size=size, usage=wgpu.BufferUsage.MAP_READ | wgpu.BufferUsage.COPY_DST
            )
        stage = self.staging[size]
        start = t = now()
        enc = self.d.create_command_encoder()
        offset = 0
        for b in buffers:
            enc.copy_buffer_to_buffer(b, 0, stage, offset, b.size)
            offset += b.size
        cmd = enc.finish()
        t = self.mark("pack_encode", t)
        self.q.submit([cmd])
        t = self.mark("pack_submit", t)
        stage.map_sync(wgpu.MapMode.READ)
        try:
            data = np.frombuffer(stage.read_mapped(), dtype=F).copy()
        finally:
            stage.unmap()
        self.mark("pack_map", t)
        if self.meter:
            self.reads.append((tag, size, now() - start))
        self.download += size
        offset = 0
        out = []
        for b in buffers:
            n = b.size // 4
            out.append(data[offset : offset + n])
            offset += n
        return out

    def read(self, name, dtype=F):
        # M528 reads both forces then continuity, with no intervening writes.
        if name in self.load_group:
            if name == self.load_group[0]:
                if self.pending_loads:
                    raise RuntimeError("Unconsumed loads")
                self.pending_loads = dict(zip(self.load_group, self.packed(self.load_group, "loads")))
            return self.pending_loads.pop(name)
        if self.meter and name not in self.tags:
            # Independent Blood checks read full fields, outside the solver timer.
            self.meter = False
            try:
                return super().read(name, dtype)
            finally:
                self.meter = True
        start = now()
        arr = super().read(name, dtype)
        self.mark("read", start)
        return arr

    def release(self):
        for b in self.staging.values():
            b.destroy()
        self.staging.clear()
        super().release()
