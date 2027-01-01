"""Native WebGPU command plans. Device resources live for one solver instance."""

from pathlib import Path
import sys
import numpy as np
import wgpu

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "M527"
sys.path.insert(0, str(BASE))
F = np.float32
I = np.int32


def adapter(allow_cpu):
    backend = "Metal" if sys.platform == "darwin" else "Vulkan"
    choices = wgpu.gpu.enumerate_adapters_sync()
    for a in choices:
        if a.info["backend_type"] != backend:
            continue
        if not allow_cpu and a.info["adapter_type"] == "CPU":
            continue
        return a
    raise RuntimeError(f"No {backend} hardware adapter. Found {[dict(a.info) for a in choices]}")


class GPU:
    def __init__(self, allow_cpu=False):
        a = adapter(allow_cpu)
        self.info = dict(a.info)
        self.d = a.request_device_sync()
        self.q = self.d.queue
        self.pipelines = {}
        self.groups = {}
        self.buffers = {}
        self.download = self.upload = self.submits = 0
        self.serial = 0

    def buf(self, name, values):
        if name in self.buffers:
            raise ValueError("Duplicate buffer " + name)
        array = None
        if isinstance(values, (int, np.integer)):
            size = int(values) * 4
        else:
            array = np.ascontiguousarray(values)
            if array.dtype not in (np.float32, np.int32, np.uint32):
                raise TypeError(name)
            size = array.nbytes
        if not 0 < size <= self.d.limits["max-storage-buffer-binding-size"]:
            raise ValueError((name, size))
        u = wgpu.BufferUsage
        self.buffers[name] = self.d.create_buffer(
            label=name, size=size, usage=u.STORAGE | u.COPY_SRC | u.COPY_DST
        )
        if array is not None:
            self.write(name, array)
        return name

    def temp(self, size):
        self.serial += 1
        return self.buf("tmp" + str(self.serial), size)

    def write(self, name, array):
        b = self.buffers[name]
        if b.size != array.nbytes or array.dtype.itemsize != 4:
            raise ValueError("Incorrect field length " + name)
        self.q.write_buffer(b, 0, array)
        self.upload += b.size

    def read(self, name, dtype=F):
        b = self.buffers[name]
        self.download += b.size
        return np.frombuffer(self.q.read_buffer(b), dtype).copy()

    def kernel(self, name, n, *buffers):
        if not 0 < n <= 8388480 or len(buffers) > 8:
            raise ValueError((name, n, buffers))
        if name not in self.pipelines:
            path = ROOT / "kernels" / (name + ".wgsl")
            if path.exists():
                code = path.read_text()
                if "// common" in code:
                    code = code.replace("// common", (ROOT / "kernels/common.wgsl").read_text())
            else:
                code = (BASE / "shaders" / (name + ".wgsl")).read_text()
            module = self.d.create_shader_module(label=name, code=code)
            self.pipelines[name] = self.d.create_compute_pipeline(
                label=name, layout="auto", compute=dict(module=module, entry_point="main")
            )
        p = self.pipelines[name]
        key = (name, buffers)
        if key not in self.groups:
            entries = [
                dict(binding=j, resource=dict(buffer=self.buffers[k], size=self.buffers[k].size))
                for j, k in enumerate(buffers)
            ]
            self.groups[key] = self.d.create_bind_group(
                label=name, layout=p.get_bind_group_layout(0), entries=entries
            )
        return p, self.groups[key], int((n + 127) // 128)

    def run(self, ops):
        enc = self.d.create_command_encoder()
        compute = enc.begin_compute_pass()
        for pipe, group, count in ops:
            compute.set_pipeline(pipe)
            compute.set_bind_group(0, group)
            compute.dispatch_workgroups(count)
        compute.end()
        self.q.submit([enc.finish()])
        self.submits += 1

    def release(self):
        self.q.on_submitted_work_done_sync()
        self.groups.clear()
        for buf in self.buffers.values():
            buf.destroy()
        self.buffers.clear()
        self.download = self.upload = self.submits = 0

    def close(self):
        self.release()
        self.d.destroy()


def csr(labels, n):
    order = np.argsort(labels, kind="stable")
    off = np.r_[0, np.cumsum(np.bincount(labels, minlength=n))].astype(I)
    return off, order.astype(I)
