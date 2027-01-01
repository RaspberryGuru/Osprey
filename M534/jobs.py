"""One live solver, one immutable topology and per-condition restart files."""

import hashlib
import json
import numpy as np

from backend import Connectivity, activate, create, now, one, restore, solve
from benchmark import save
from airframes import Template
from selection import settled, summarize


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def store_state(path, e, trace, key):
    tmp = path.with_suffix(".tmp")
    fields = {name: e.g.read(name) for name in e.fields}
    # Only the mass flux is read before the first stress assembly.
    fields["phi"] = e.g.read("flow")[::4].copy()
    with tmp.open("wb") as f:
        np.savez(f, key=key, trace=trace, **fields)
    checksum = digest(tmp)
    tmp.replace(path)
    return checksum


def recover(path, e, key, checksum):
    if digest(path) != checksum:
        raise ValueError("Checkpoint checksum mismatch")
    with np.load(path, allow_pickle=False) as z:
        if z["key"].item() != key:
            raise ValueError("Wrong geometry or operating point")
        fields = {k: z[k] for k in e.fields}
        flow = np.zeros((e.sim.m.nf, 4), np.float32)
        flow[:, 0] = z["phi"]
        fields["flow"] = flow
        if not all(np.isfinite(a).all() and a.dtype == np.float32 for a in fields.values()):
            raise ValueError("Invalid field restart")
        restore(e.g, fields)
        return z["trace"].tolist()


class Jobs:
    def __init__(self, g, lib, root, pool, folder, signature, mode):
        self.g, self.lib, self.pool = g, lib, pool
        self.template = Template(root)
        self.folder, self.signature, self.mode = folder, signature, mode
        self.cache = Connectivity()
        self.last_key = None
        self.last_mesh = None
        self.timing = []
        ref = solve.Simple(lib, root)
        self.cells = ref.m.cell.copy().reshape(-1, 5)
        self.disk = (ref.src.reshape(-1, 3) != 0).any(axis=1)
        self.vol_ref = self.cells[:, 3]

    def run(self, name, genes, tag, alpha, delta, cap, finish=False):
        start = now()
        directory = self.folder / ("c-" + name)
        directory.mkdir(exist_ok=True)
        path = directory / (tag + ".json")
        key = hashlib.sha256(
            json.dumps([self.signature, name, genes, tag, alpha, delta]).encode()
        ).hexdigest()
        previous = None
        if path.exists():
            previous = json.loads(path.read_text())
            if previous["key"] != key:
                raise ValueError("Incompatible case checkpoint")
            if previous["done"] or previous["steps"] >= cap:
                # Earlier stage decisions always use their own prefix on resume.
                return summarize(previous["trace"][:cap], alpha) | dict(delta=delta, alpha=alpha)
        mesh = self.template.write(genes, alpha, delta)
        # The private unpacked fixture has immutable face addressing. Reuse
        # metric coefficients and wall distance only for identical vertices.
        same = self.last_key == mesh["point_hash"]
        sim = solve.Simple(self.lib, self.template.root, mesh=self.last_mesh if same else None)
        self.last_key, self.last_mesh = mesh["point_hash"], sim.m
        mesh["metric_hit"] = same
        cells = sim.m.cell.reshape(-1, 5)
        ratio = cells[:, 3] / self.vol_ref
        if not (
            0.70 < ratio.min()
            and ratio.max() < 1.35
            and np.array_equal(cells[self.disk, :4], self.cells[self.disk, :4])
        ):
            raise ArithmeticError("Unsafe mesh deformation or changed disk support")
        mesh.update(min_vol_ratio=float(ratio.min()), max_vol_ratio=float(ratio.max()))
        built = now()
        try:
            g = self.g
            e, _ = create(g, sim, self.pool, self.cache)
            if self.mode != "stock":
                activate(e, self.mode != "compact")
            trace = []
            if previous:
                state = directory / previous["restart"]
                if state.parent != directory:
                    raise ValueError("Restart outside job")
                trace = recover(state, e, key, previous["checksum"])
                if trace != previous["trace"]:
                    raise ValueError("Trace mismatch")
            first = len(trace)
            g.q.on_submitted_work_done_sync()
            ready = now()
            print(
                f"{name:<8} {tag:<7} α {alpha:+.3f}°  δ {delta:+.3f}°  {first} → {cap}", flush=True
            )
            solver = 0.0
            cycles = 0
            for i in range(first + 1, cap + 1):
                row = one(e, i, i == first + 1 or i == cap or (finish and i % 40 == 0))
                trace.append([float(x) for x in row["loads"][:4]])
                solver += row["wall"]
                cycles += row["pressure"]["cycles"]
                if i % 40 == 0:
                    print(f"    {i}/{cap} · {solver:.1f} solver s", flush=True)
                if finish and settled(trace):
                    break
            solved = now()
            record = summarize(trace, alpha) | dict(alpha=alpha, delta=delta)
            data = dict(
                key=key, genes=genes, tag=tag, mesh=mesh, trace=trace, done=finish, **record
            )
            if not finish:
                state = directory / f"{tag}-{len(trace)}.npz"
                data.update(restart=state.name, checksum=store_state(state, e, trace, key))
            data["segments"] = previous["segments"][:] if previous else []
            timing = dict(
                name=name,
                tag=tag,
                start=first,
                end=len(trace),
                mesh_s=built - start,
                setup_restore_s=ready - built,
                solver_s=solver,
                iteration_wall_s=solved - ready,
                cycles=cycles,
                state_write_s=now() - solved,
            )
            data["segments"].append(timing)
            save(data, path)
            if previous:
                # Superseded temporary field snapshot created by this job.
                old = directory / f"{tag}-{first}.npz"
                if previous["restart"] == old.name:
                    old.unlink(missing_ok=True)
            self.timing.append(timing)
            return record
        finally:
            self.g.release()
