"""One queue owner. Each CPU driver yields only when its own fields are needed."""

from concurrent.futures import Future, ThreadPoolExecutor
from queue import Queue
from lanes import np, wgpu, now, restore
from compare import paired_step
from driver import dispatch


class Coordinator:
    def __init__(self, g, mode):
        self.d, self.q = g.d, g.q
        self.mode = mode
        self.inbox = Queue()
        self.stage = None
        self.rounds = self.submits = self.maps = 0
        self.failed = None

    def request(self, g, names):
        future = Future()
        self.inbox.put((g, g.commands, names, future))
        g.commands = []
        return future.result()

    def worker(self, e, first, count, ref):
        g = e.g
        g.commands = []
        g.coordinator = self
        try:
            errors = []
            for i in range(first, first + count):
                row = e.step()
                row.update(step=i, guarded={k: v["guarded_components"] for k, v in row.pop("sgs").items()})
                errors.append(paired_step(row, ref[i]))
            if g.commands or g.pending_loads:
                raise RuntimeError("Unflushed operations")
            return errors
        finally:
            g.coordinator = None
            self.inbox.put(None)

    def send(self, requests):
        # Preserve write/compute order. Any upload following a dispatch flushes
        # previously encoded work before queue.write_buffer. Separate lane fields.
        enc = self.d.create_command_encoder()
        pos = 0
        slices = []
        dirty = False
        for g, commands, names, _ in requests:
            for action, payload in commands:
                if action == "write":
                    if dirty:
                        self.q.submit([enc.finish()])
                        self.submits += 1
                        enc = self.d.create_command_encoder()
                        dirty = False
                    key, data = payload
                    if key in g.static or data.nbytes != g.buffers[key].size:
                        raise ValueError(key)
                    self.q.write_buffer(g.buffers[key], 0, data)
                else:
                    p = enc.begin_compute_pass()
                    dispatch(p, payload)
                    p.end()
                    dirty = True
            spans = []
            for name in names:
                b = g.buffers[name]
                spans.append((pos, b))
                pos += b.size
            slices.append(spans)
        if self.stage is None or self.stage.size < pos:
            if self.stage:
                self.stage.destroy()
            self.stage = self.d.create_buffer(
                size=max(65536, pos), usage=wgpu.BufferUsage.COPY_DST | wgpu.BufferUsage.MAP_READ
            )
        for spans in slices:
            for offset, b in spans:
                enc.copy_buffer_to_buffer(b, 0, self.stage, offset, b.size)
        self.q.submit([enc.finish()])
        self.submits += 1
        self.stage.map_sync(wgpu.MapMode.READ, 0, pos)
        try:
            data = self.stage.read_mapped(0, pos)
            results = [
                [np.frombuffer(data, np.float32, b.size // 4, offset).copy() for offset, b in spans]
                for spans in slices
            ]
        finally:
            self.stage.unmap()
        self.maps += 1
        for request, result in zip(requests, results):
            request[-1].set_result(result)

    def drive(self, engines, starts, count, ref):
        # At most one outstanding request per live lane. A finished lane retires,
        # so mismatched PCG/SGS lengths never require dummy solver iterations.
        alive = len(engines)
        with ThreadPoolExecutor(alive) as pool:
            jobs = [pool.submit(self.worker, e, i, count, ref) for e, i in zip(engines, starts)]
            while alive:
                batch = []
                for _ in range(alive):
                    item = self.inbox.get()
                    if item is None:
                        alive -= 1
                    else:
                        batch.append(item)
                if not batch:
                    continue
                self.rounds += 1
                if self.failed is None:
                    try:
                        if self.mode == "batched":
                            self.send(batch)
                        else:
                            for request in batch:
                                self.send([request])
                    except BaseException as ex:
                        self.failed = ex
                if self.failed:
                    for *_, f in batch:
                        if not f.done():
                            f.set_exception(self.failed)
            return [j.result() for j in jobs]

    def run(self, engines, states, count, ref):
        starts = [241 if i % 2 == 0 else 1 for i in range(len(engines))]
        for e, i in zip(engines, starts):
            restore(e.g, states[i])
        self.q.on_submitted_work_done_sync()
        t = now()
        try:
            if self.mode == "serial":
                errors = [self.drive([e], [i], count, ref)[0] for e, i in zip(engines, starts)]
            else:
                errors = self.drive(engines, starts, count, ref)
            self.q.on_submitted_work_done_sync()
            dt = now() - t
            return dict(
                mode=self.mode,
                width=len(engines),
                starts=starts,
                steps=count * len(engines),
                elapsed_s=dt,
                steps_s=count * len(engines) / dt,
                rounds=self.rounds,
                submits=self.submits,
                maps=self.maps,
                peak_abs=np.max(errors, axis=(0, 1)).tolist(),
            )
        finally:
            if self.stage:
                self.stage.destroy()
