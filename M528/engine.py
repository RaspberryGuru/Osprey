"""Resident FP32 SIMPLE, with one independent numerical state per case."""

from time import perf_counter as now
from native import np, F, I, csr
from pcg import PressurePlan
import transport


def topology(m):
    n, nf, ni = m.n, m.nf, m.ni
    off, order = csr(np.r_[m.owner, m.neighbour], n)
    links = np.zeros((nf, 4), I)
    links[:, 0] = m.owner
    links[:ni, 1] = m.neighbour
    links[ni:, 1] = np.arange(n, n + nf - ni)
    links[:, 2] = m.patch
    edge = np.zeros((nf + ni, 4), I)
    edge[:nf, 0] = links[:, 1]
    edge[:nf, 1] = np.arange(nf)
    edge[:nf, 3] = m.patch
    edge[nf:, 0] = m.owner[:ni]
    edge[nf:, 1] = np.arange(ni)
    edge[nf:, 2] = 1
    return dict(off=off, edge=edge[order], links=links)


def coloring(sim):
    m = sim.m
    b = transport.buffers(sim.lib, m)
    ids = np.empty(m.n, I)
    sim.lib.call("fv_paint", b.off, b.col, ids)
    if np.any(ids[m.owner[: m.ni]] == ids[m.neighbour]):
        raise ValueError("Invalid transport coloring")
    return [np.flatnonzero(ids == j).astype(I) for j in range(ids.max() + 1)]


def metrics(sim):
    m = sim.m
    cell = m.cell.reshape(-1, 5)
    face = m.face.reshape(-1, 12).copy()
    face[m.ni :, 7] = 0.0
    src = np.column_stack((sim.src.reshape(-1, 3) * cell[:, 3:4], cell[:, 3]))
    return dict(cell=cell[:, :4].copy(), face=face, y=cell[:, 4].copy(), src=src)


def sum4(g, name, n):
    seq = []
    while n > 1:
        lanes = (n + 7) // 8
        n = (lanes + 127) // 128
        dst = g.temp(n * 4)
        seq.append(g.kernel("sum4", lanes, name, dst))
        name = dst
    return seq, name


def wall_weights(sim):
    """Precompute pressure moments about the actual CG, without grouping faces."""
    m = sim.m
    body = m.patch == 4
    f = m.face.reshape(-1, 12)[body].astype(float)
    x, _, z = (f[:, 4:7] - sim.reference[:3].astype(float) * 0.001).T
    return m.owner[body], 2.408 * np.stack([f[:, 0], f[:, 2], z * f[:, 0] - x * f[:, 2]])


class Engine:
    def __init__(self, g, sim, pool, connectivity=None):
        self.sim, self.g, self.pool = sim, g, pool
        self.pcg = None
        self.wall = pool.submit(wall_weights, sim)
        m = sim.m
        n, nf, ni = m.n, m.nf, m.ni
        nb = nf - ni
        if connectivity is None:
            jobs = [pool.submit(fn, arg) for fn, arg in ((topology, m), (metrics, sim), (coloring, sim))]
        else:
            topology_job, colors_job = connectivity(sim, pool)
            jobs = [topology_job, pool.submit(metrics, sim), colors_job]
        for job in jobs[:2]:
            for key, val in job.result().items():
                g.buf(key, val)
        colors = jobs[2].result()
        self.sizes = [len(ids) for ids in colors]
        self.volume = m.cell[3::5].sum(dtype=float)
        self.rotation = sim.reference[[3, 5]].astype(float)
        self.rotation /= np.linalg.norm(self.rotation)
        g.buf("reference", sim.reference)
        for key, size in dict(
            flow=4 * nf,
            tau=4 * nf,
            eq=8 * n,
            h=4 * n,
            upper=ni,
            ground=n,
            rhs=n,
            x=n,
            mass=n,
            err=n,
            mask=5,
            res=4 * n,
            aux=4 * n,
            blend=2 * (n + nb),
            gk=3 * n,
            gw=3 * n,
            loads=8 * nb,
        ).items():
            g.buf(key, size)
        self.fields = "u p k omega nut gp gu".split()
        for name in self.fields:
            g.buf(name, getattr(sim, name).size)
        self.reset()
        self.sweeps = {}
        ids = [g.temp(v) for v in colors]
        for field in ["u", "k", "omega"]:
            ops = [
                g.kernel("sweep", count, "off", "edge", "flow", "eq", "mask", buf, field)
                for count, buf in zip(self.sizes, ids)
            ]
            self.sweeps[field] = ops + ops[::-1]
        self.sum, self.res = sum4(g, "res", n)
        self.loads = []
        self.forces = []
        for name in ["pressure", "shear"]:
            g.buf(name, 4 * nb)
            ops, out = sum4(g, name, nb)
            self.loads += ops
            self.forces.append(out)
        self.nb = nb

    def reset(self):
        for name in self.fields:
            self.g.write(name, getattr(self.sim, name))
        flow = np.zeros((self.sim.m.nf, 4), F)
        flow[:, 0] = self.sim.phi
        self.g.write("flow", flow)

    def op(self, name, args, size=None):
        return self.g.kernel(name, size or self.sim.m.n, *args.split())

    def transport(self, field, pre):
        g = self.g
        dim = 3 if field == "u" else 1
        residual = [self.op("residual", "off edge flow eq mask " + field + " res")] + self.sum
        mask = np.array([1, 1, 1, dim, 0], I)
        count = np.zeros(dim, I)
        log = self.sgs[field] = dict(raw=[], checks=[], guarded_components=[])
        for j in range(9):
            g.write("mask", mask)
            g.run(pre + residual)
            err = g.read(self.res)[:dim]
            if not np.isfinite(err).all():
                raise ArithmeticError(field + " nonfinite residual at sweep " + str(j))
            log["raw"].append(err.tolist())
            if j == 0:
                tol = 0.1 * err
                log["target"] = tol.tolist()
            mask[:dim] &= (err > tol).astype(I)
            if not mask[:dim].any():
                break
            # Test a representable update only for still-active components.
            # This extra dispatch never writes the field or changes the RHS.
            if j >= 3:
                mask[4] = 1
                g.write("mask", mask)
                g.run(residual)
                defect = g.read(self.res)[:dim]
                mask[4] = 0
                if not np.isfinite(defect).all() or np.any(defect >= 3.4e38):
                    raise ArithmeticError(field + " invalid FP32 correction")
                log["checks"].append(dict(sweep=j, guarded=defect.tolist()))
                accepted = np.flatnonzero((mask[:dim] != 0) & (defect <= tol))
                log["guarded_components"].extend(accepted.tolist())
                mask[accepted] = 0
                if not mask[:dim].any():
                    break
            if j == 8:
                raise ArithmeticError(
                    f"{field} exceeded SGS cap, unresolved components {np.flatnonzero(mask[:dim]).tolist()}, "
                    f"raw {err.tolist()}, guarded {defect.tolist()}, target {tol.tolist()}"
                )
            count += mask[:dim]
            pre = self.sweeps[field]
        return count.tolist()

    def step(self, audit=False):
        g, s, k = self.g, self.sim, self.op
        n, nf = s.m.n, s.m.nf

        def grad(q, y):
            return k("gradient", "off edge face cell " + q + " " + y, n * (3 if q == "u" else 1))

        def scalar(q, y):
            return [
                k("advect_" + q, "links face " + q + " " + y + " blend nut flow tau", nf),
                k("scalar", "off edge flow tau " + q + " eq"),
            ]

        def bound(q):
            return [k("repair", "off edge face " + q + " err"), k("bound", "err " + q)]

        self.sgs = {}
        start = now()
        before = g.upload, g.download, g.submits
        counts = self.transport(
            "u",
            [
                k("stress", "links face u gu nut flow tau", nf),
                k("momentum", "off edge flow tau u gp src eq"),
            ],
        )
        a = now()
        g.run(
            [
                k("predict", "off edge flow u gp eq cell h"),
                k("poisson", "links face u h p gp flow upper", nf),
                k("rhs", "off edge flow p x ground rhs"),
            ]
        )
        if self.pcg is None:
            self.pcg = PressurePlan(g, s.coupled, self.pool)
        pressure = self.pcg.solve()
        b = now()
        if audit:
            pressure["blood"] = self.pcg.check()
            pressure["converged"] &= pressure["blood"]["passed"]
        c = now()
        counts += self.transport(
            "omega",
            [
                k("flux", "links x flow", nf),
                k("mass", "off edge flow mass err"),
                *self.pcg.mass,
                k("relax", "off edge x p"),
                grad("p", "gp"),
                k("velocity", "off edge h gp u"),
                grad("u", "gu"),
                k("production", "off edge face u gu k nut aux"),
                k("wall", "off edge aux y k omega"),
                grad("k", "gk"),
                grad("omega", "gw"),
                k("blend", "y k omega gk gw blend"),
                k("inlet", "links face y k omega gk gw blend", self.nb),
                k("frequency", "cell y k omega aux mass blend eq"),
            ]
            + scalar("omega", "gw"),
        )
        d = now()
        counts += self.transport(
            "k", bound("omega") + [k("energy", "cell k omega aux mass y eq")] + scalar("k", "gk")
        )
        e = now()
        g.run(
            bound("k")
            + [
                k("viscosity", "y k omega aux nut"),
                k("ghost", "links face y u gu k omega nut", self.nb),
                k("loads", "links face u gu p nut reference loads", self.nb),
                k("separate", "loads pressure shear", self.nb),
            ]
            + self.loads
        )
        forces = np.concatenate([g.read(buf)[:3] for buf in self.forces]).astype(float) * 2.408
        fx, fz, my = forces[:3] + forces[3:]
        cs, sn = self.rotation
        loads = [
            cs * fz - sn * fx,
            cs * fx + sn * fz,
            my,
            float(g.read(self.pcg.continuity)[0]) / self.volume,
            *forces,
        ]
        if not np.isfinite(loads).all():
            raise ArithmeticError("Nonfinite loads")
        end = now()
        profile = dict(gp={}, gu={}, submissions=g.submits - before[2])
        if audit:
            for field, gradient in [("p", "gp"), ("u", "gu")]:
                ref = getattr(s, gradient)
                transport.gradient(s.lib, s.m, g.read(field), ref)
                delta = g.read(gradient) - ref
                profile[gradient]["relative_l2"] = float(
                    np.linalg.norm(delta) / max(1e-15, np.linalg.norm(ref))
                )
        return dict(
            kind="hybrid",
            wall=(b - start) + (end - c),
            pressure=pressure,
            profile=profile,
            loads=loads,
            sweeps=counts,
            sgs=self.sgs,
            stages_s=dict(
                momentum=a - start,
                pressure=b - a,
                correction_omega=d - c,
                k=e - d,
                viscosity_loads=end - e,
            ),
            audit_s=c - b + now() - end,
            upload_bytes=g.upload - before[0],
            download_bytes=g.download - before[1],
        )
