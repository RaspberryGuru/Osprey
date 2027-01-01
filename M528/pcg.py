"""Multigrid-preconditioned CG. Only topology is frozen across SIMPLE steps."""

from native import F, I, csr, np


def layout(pair):
    fine, coarse = pair
    row, index = csr(np.r_[fine.owner, fine.col], fine.n)
    col = np.r_[fine.col, fine.owner][index]
    ranges, child = csr(fine.group, coarse.n)
    valid = np.flatnonzero(fine.edges >= 0)
    sums, perm = csr(fine.edges[valid], len(coarse.w))
    return row, col, index % len(fine.col), fine.group, ranges, child, sums, valid[perm].astype(I)


class PressurePlan:
    def __init__(self, g, cpu, pool):
        self.cpu, self.g = cpu, g
        k, t = g.kernel, g.temp
        f = cpu.levels[0]
        n = f.n
        if cpu.permutation is not None:
            raise ValueError("Require owner-sorted pressure rows")
        w, ground = g.read("upper"), g.read("ground")
        diag = ground + np.bincount(f.owner, w, minlength=n) + np.bincount(f.col, w, minlength=n)
        cpu._setup(diag.astype(F), w, ground)
        grids = cpu.levels
        R = [t(l.n) for l in grids]
        Z = [t(l.n) for l in grids]
        refresh, down, up = [], [], []
        src, bd = "upper", "ground"
        pairs = list(zip(grids, grids[1:]))
        for j, arrays in enumerate(pool.map(layout, pairs)):
            l, c = pairs[j]
            off, col, index, parent, ranges, child, sums, perm = map(t, arrays)
            weight, inv = t(2 * len(l.col)), t(l.n)
            a = [off, col, weight]
            if j == 0:
                A = a + [bd]
            to, bc = t(len(c.w)), t(c.n)
            refresh.extend(
                [
                    k("refresh", 2 * len(l.col), index, src, weight),
                    k("inverse", l.n, off, weight, bd, inv),
                    k("gather_sum", len(c.w), sums, perm, src, to),
                    k("gather_sum", c.n, ranges, child, bd, bc),
                ]
            )
            down.append(k("down", c.n, *a, inv, ranges, child, R[j], R[j + 1]))
            up.append(k("up", l.n, *a, inv, parent, R[j], Z[j + 1], Z[j]))
            src, bd = to, bc
        self.src, self.bd, self.factor = src, bd, t(cpu.factor.size)
        cycle = down + [k("coarse", 1, self.factor, R[-1], Z[-1])] + up[::-1]
        r, z = R[0], Z[0]
        d, ad, r0, scale, err = [t(n) for _ in range(5)]
        prev, fail, self.summary = t(1), t(1), t(1)
        one = t(np.ones(n, F))

        def dot(seq, a, b):
            size = n
            while True:
                lanes = (size + 7) // 8
                size = (lanes + 127) // 128
                out = t(size)
                seq.append(k("tiled", lanes, a, b, out))
                if size == 1:
                    return out
                a, b = out, t(np.ones(size, F))

        mean = dot(refresh, "x", one)
        product = k("spmv", n, *A, "x", ad)
        self.restart = [
            product,
            k("normalizer", n, ad, "rhs", "ground", mean, r0, scale, err),
            k("init", n, r0, "x", r, d, prev, fail),
        ]
        refresh += self.restart
        self.norm = dot(refresh, scale, one)
        self.err = dot(refresh, err, one)
        self.refresh = refresh
        self.mass = []
        self.continuity = dot(self.mass, "err", one)
        rho = dot(cycle, r, z)
        cycle.extend([k("direction", n, z, prev, rho, d), k("spmv", n, *A, d, ad)])
        den = dot(cycle, d, ad)
        cycle.append(k("advance", n, d, ad, rho, den, "x", r, prev, fail))
        audit = [product, k("diff", n, "rhs", ad)]
        norm = dot(audit, ad, one)
        audit.append(k("report", 1, norm, fail, self.summary))
        self.blocks = {i: cycle * i + audit for i in [1, 2, 4]}

    def solve(self):
        g, c = self.g, self.cpu
        g.run(self.refresh)
        last = c.levels[-1]
        c.call("pr_factor", last.off, last.col, g.read(self.src), g.read(self.bd), c.factor)
        g.write(self.factor, c.factor)
        scale = float(g.read(self.norm)[0]) + 1e-30
        err = initial = float(g.read(self.err)[0]) / scale
        if not np.isfinite([err, scale]).all():
            raise ArithmeticError("Pressure normalization")
        target = max(1e-7, initial * 0.01)
        cycles = restarts = 0
        while err > target and cycles < 48:
            width = 4 if err > 12 * target else 2 if err > 2 * target else 1
            while cycles + width > 48:
                width //= 2
            g.run(self.blocks[width])
            cycles += width
            old = err
            err = float(g.read(self.summary)[0]) / scale
            if err < 0 or not np.isfinite(err):
                raise ArithmeticError("PCG breakdown")
            if err > target and err >= 0.98 * old:
                restarts += 1
                g.run(self.restart)
        return dict(
            initial=initial,
            final=err,
            cycles=cycles,
            restarts=restarts,
            target=target,
            converged=err <= target,
        )

    def check(self):
        """Independent native Blood residual with the actual device coefficients."""
        g, c = self.g, self.cpu
        l = c.levels[0]
        op = l.off, l.col, g.read("upper"), g.read("ground"), g.read("rhs")
        for first, p in [(1, g.read("p")[: l.n]), (0, g.read("x"))]:
            c.call("pr_residual", *op, p, first, l.b, c.y, c.state)
        return dict(final=float(c.state[2]), target=float(c.state[6]), passed=bool(c.state[7]))
