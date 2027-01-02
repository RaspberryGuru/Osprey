"""Native FP32 lane for a freshly built aircraft. Mesh generation happens once per geometry."""

import sys, math, os, json, hashlib, subprocess, shutil
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "M534"), str(HERE / "mesh")]
from backend import Connectivity, create, now, one, solve, control, unpack, bindings, SolverLane
from jobs import store_state, recover, digest
from benchmark import save
from selection import settled, summarize
import mesh517, passage87
from solver517 import _prepare
from airframes import THRUST, ALPHA, ELEVATOR
from concurrent.futures import ThreadPoolExecutor


def read(p):
    return json.loads(p.read_text())


def write(p, obj):
    save(obj, p)


def build(directory, rows, native):
    stage = directory / "build"
    stage.mkdir(parents=True, exist_ok=True)
    req = stage / "requests.json"
    if req.exists() and read(req) != rows:
        raise RuntimeError("Mesh queue changed")
    write(req, rows)
    if native:
        cmd = [sys.executable, str(HERE / "mesh/generate.py"), str(stage)]
    else:
        cmd = [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "-v",
            str(stage) + ":/run536",
            "osprey-m536:local",
            "/run536",
        ]
    if not (stage / "accepted.json").exists() and not (stage / "failed.json").exists():
        subprocess.run(cmd, check=True)
    if (stage / "failed.json").exists():
        return None, read(stage / "failed.json")
    result = read(stage / "accepted.json")
    src = stage / "generated"
    (src / "case/constant/polyMesh/neutral").write_bytes(
        (src / "case/constant/polyMesh/points").read_bytes()
    )
    write(src / "accepted.json", result)
    return src, result


def interp(curve, T):
    if not curve[0, 0] <= T <= curve[-1, 0]:
        raise ArithmeticError("Thrust outside propeller map")
    j = int(np.clip(np.searchsorted(curve[:, 0], T), 1, len(curve) - 1))
    t = (T - curve[j - 1, 0]) / (curve[j, 0] - curve[j - 1, 0])
    return j, t, (1 - t) * curve[j - 1] + t * curve[j]


def summary(trace, alpha, delta, T, report, p):
    s = summarize(trace, alpha)
    a = math.radians(alpha)
    lever = (p["pivotZ"] - report["cg_mm"][2]) * 0.001
    s.update(
        balance=(
            np.asarray(s["skin"])
            + [2 * T * math.sin(a) - report["weight_N"], -2 * T * math.cos(a), -2 * T * lever]
        ).tolist(),
        alpha=alpha,
        delta=delta,
        thrust=T,
    )
    _, _, (_, rpm, watts) = interp(np.asarray(report["curve"]), T)
    return dict(**s, watts=float(watts), rpm=float(rpm))


class Trials:
    def __init__(self, folder, g, lib, pool, key):
        self.folder = folder
        self.g, self.lib, self.pool, self.key = g, lib, pool, key
        self.base = base = folder / "geometry"
        self.info = read(base / "accepted.json")
        self.report = self.info["report"]
        self.model = read(base / "model.json")
        self.p = self.model["p"]
        self.cache = Connectivity()
        self.pm = base / "case/constant/polyMesh"
        self.last = None
        self.mesh = None
        self.cells = None

    def setup(self, alpha, delta, T):
        if not (-2 <= alpha <= 4 and abs(delta) <= 5):
            raise ArithmeticError("Outside local trim bounds")
        pm = self.pm
        if self.cells is None:
            shutil.copyfile(pm / "neutral", pm / "points")
            self.mesh = solve.geometry.load(self.lib, self.base / "case", wave=True)
            self.cells = self.mesh.cell.reshape(-1, 5).copy()
            self.last = 0.0
        if self.last != delta:
            shutil.copyfile(pm / "neutral", pm / "points")
            if delta:
                mesh517.rotate_elevator(pm, self.model, delta)
            self.mesh = None
            self.last = delta
        write(self.base / "op.json", dict(alpha=alpha))
        _prepare(self.base, "cruise", 320)
        sim = solve.Simple(self.lib, self.base, mesh=self.mesh)
        self.mesh = sim.m
        cells = sim.m.cell.reshape(-1, 5)
        ratio = cells[:, 3] / self.cells[:, 3]
        with np.load(self.base / "loading.npz", allow_pickle=False) as db:
            idx = db["idx"]
            if not (
                self.cells[:, 3].min() > 0
                and 0.70 < ratio.min()
                and ratio.max() < 1.35
                and np.array_equal(self.cells[idx, :4], cells[idx, :4])
            ):
                raise ArithmeticError(
                    f"Unsafe elevator deformation {ratio.min()}…{ratio.max()} or moved disk"
                )
            j, t, _ = interp(db["curve"], T)
            A = db["a"]
            sim.src.fill(0)
            sim.src.reshape(-1, 3)[idx] = (1 - t) * A[j - 1] + t * A[j]
            F = 1.204 * cells[idx, 3].astype(float) @ sim.src.reshape(-1, 3)[idx]
            if not np.allclose(F, [T, 0, 0], atol=2e-3):
                raise ArithmeticError("Disk normalization " + str(F))
        return sim, dict(
            cells=sim.m.n,
            min_ratio=float(ratio.min()),
            max_ratio=float(ratio.max()),
            force=F.tolist(),
        )

    def case(self, tag, alpha, delta, T, cap, final=False, capture=None):
        start = now()
        path = self.folder / (tag + ".json")
        key = hashlib.sha256(
            json.dumps(
                [
                    self.key,
                    self.info["row"]["key"],
                    self.report["grid"]["points_sha256"],
                    tag,
                    alpha,
                    delta,
                    T,
                ]
            ).encode()
        ).hexdigest()
        prev = read(path) if path.exists() else None

        def describe(trace):
            return summary(trace, alpha, delta, T, self.report, self.p)

        if prev:
            if prev["key"] != key:
                raise RuntimeError("Case signature mismatch")
            if prev["done"] or len(prev["trace"]) >= cap:
                return describe(prev["trace"][:cap]) | dict(duct=prev.get("duct"))
        clock = getattr(self, "clock", None)
        stage = getattr(self, "stage", "trial")
        if clock:
            clock.mark(f"{self.info['row']['id']} · {stage} · {tag}")
        sim, meta = self.setup(alpha, delta, T)
        g = self.g
        try:
            e, _ = create(g, sim, self.pool, self.cache)
            trace = []
            if prev:
                state = self.folder / f"{tag}-{len(prev['trace'])}.npz"
                trace = recover(state, e, key, prev["checksum"])
                if trace != prev["trace"]:
                    raise RuntimeError("Trace mismatch")
            first = len(trace)
            print(
                f"  {tag:8} α {alpha:+.3f}° δ {delta:+.3f}° {T:.3f} N/disk · {sim.m.n:,} cells · {first} → {cap}",
                flush=True,
            )
            for i in range(first + 1, cap + 1):
                row = one(e, i, i == first + 1 or i == cap or (final and i % 40 == 0))
                trace.append([float(x) for x in row["loads"][:4]])
                if i % 40 == 0:
                    print(f"    {i}/{cap} · {now() - start:.1f}s", flush=True)
                if final and settled(trace):
                    break
            data = describe(trace)
            data["duct"] = None
            if tag in ("center", "trim", "corrected"):
                route = passage87._route(self.model)
                if route:
                    m = sim.m
                    data["duct"] = passage87._inspect(
                        *route,
                        self.cells[:, :3].astype(float) * 1000,
                        m.owner[: m.ni],
                        m.neighbour,
                        phi=g.read("flow")[::4][: m.ni].astype(float),
                        dome=self.p["podShape"] != "legacy",
                    )
                if capture:
                    try:
                        capture(self, sim, tag, data)
                    except Exception as exc:
                        write(self.folder / "picture_warning.json", dict(error=str(exc), tag=tag))
                        print("  Picture warning", exc, flush=True)
            log = dict(**data, key=key, trace=trace, done=final, mesh=meta)
            if not final:
                log["checksum"] = store_state(
                    self.folder / f"{tag}-{len(trace)}.npz", e, trace, key
                )
            elapsed = now() - start
            log["passes"] = (prev.get("passes", []) if prev else []) + [
                dict(stage=stage, condition=tag, start=first, end=len(trace), seconds=elapsed)
            ]
            log["seconds"] = elapsed + (prev["seconds"] if prev else 0)
            write(path, log)
            if prev:
                state.unlink(missing_ok=True)
            return data
        finally:
            g.release()
