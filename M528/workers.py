"""Additional CPU control using the same independent row sets as the GPU."""

from native import F, I, np
from engine import coloring
import bindings


class ParallelBlood(bindings.Library):
    def prepare(self, sim, pool, workers):
        self.pool = pool
        self.workers = workers
        n = sim.m.n
        self.rows = np.arange(n, dtype=I)
        self.colors = coloring(sim)
        self.work = np.empty(3 * n, F)

    def call(self, symbol, *args):
        if symbol != "fv_sgs":
            return super().call(symbol, *args)
        dim, *op, x, count = args
        dst = x.reshape(-1, dim)
        view = self.work.reshape(-1, dim)
        mask = (1 << dim) - 1
        count.fill(0)

        def compute(ids, residual):
            n = len(ids)

            def task(a, b):
                bindings.Library.call(
                    self, "fv_rows", dim, residual, mask, ids[a:b], *op, x, view[a:b].reshape(-1)
                )

            if n < 16384 or self.workers == 1:
                task(0, n)
            else:
                bounds = [i * n // self.workers for i in range(self.workers + 1)]
                list(self.pool.map(task, bounds, bounds[1:]))
            return view[:n]

        for sweep in range(9):
            sums = compute(self.rows, 1)
            err = np.array([sums[:, j].sum(dtype=F) for j in range(dim)])
            if not np.isfinite(err).all():
                raise ArithmeticError("Blood residual")
            if not sweep:
                tol = 0.1 * err
            for j in range(dim):
                if err[j] <= tol[j]:
                    mask &= ~(1 << j)
                if mask & (1 << j):
                    count[j] += 1
            if not mask:
                return 1
            if sweep == 8:
                raise ArithmeticError("Blood SGS cap")
            for ids in self.colors + self.colors[::-1]:
                dst[ids] = compute(ids, 0)
