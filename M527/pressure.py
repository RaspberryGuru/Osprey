"""FP32 pressure PCG with an agglomerated symmetric V-cycle.

Python assembles the integer graph and schedules Blood kernels. Every flux,
reduction, convergence decision and coarse solve runs in pressure.blood.
"""
import numpy as np

DIRECT = 48


def _floats(n):
    return np.empty(n, dtype=np.float32)


def _field(a, n):
    if (not isinstance(a, np.ndarray) or a.dtype != np.float32 or
            a.shape != (n,) or not a.flags.c_contiguous):
        raise ValueError('Pressure fields must be flat contiguous float32 arrays')
    return a


class _Grid:
    def __init__(self, owner, col, n):
        self.n = n
        self.owner, self.col = owner, col
        self.off = np.empty(n+1, dtype=np.int32)
        self.off[0] = 0
        np.cumsum(np.bincount(owner, minlength=n), out=self.off[1:])
        self.w = _floats(len(col))
        self.g, self.inv = _floats(n), _floats(n)
        self.b, self.x, self.lower = _floats(n), _floats(n), _floats(n)
        self.group = np.empty(n, dtype=np.int32)

    def aggregate(self, call):
        call('pr_match',self.off,self.col,self.w,self.group,self.lower)
        nc = int(self.group.max())+1
        if nc >= self.n:
            raise ArithmeticError('Unconnected or zero-weight pressure graph')
        left, right = self.group[self.owner], self.group[self.col]
        cross = left != right
        keys = (np.minimum(left,right)[cross].astype(np.int64)*nc
                + np.maximum(left,right)[cross])
        ordered, index = np.unique(keys, return_inverse=True)
        self.edges = np.full(len(left), -1, dtype=np.int32)
        self.edges[cross] = index
        return _Grid((ordered//nc).astype(np.int32), (ordered%nc).astype(np.int32), nc)


class Pressure:
    """One reusable, single-caller hierarchy per ordered mesh topology.

    owner may include boundary faces after the len(neighbour) internal faces.
    Output p is updated in place. Supply per-cell outlet conductance as
    boundary for exact row sums, particularly on nearly Neumann matrices.
    """
    def __init__(self, lib, owner, neighbour, n):
        if not 0 < n < 2**31 or len(neighbour) >= 2**31 or len(owner)<len(neighbour):
            raise ValueError('Bad pressure graph size')
        lo, hi = np.asarray(owner)[:len(neighbour)], np.asarray(neighbour)
        for a in (lo, hi):
            if a.ndim != 1 or a.dtype.kind not in 'iu' or np.any(a<0) or np.any(a>=n):
                raise ValueError('Invalid pressure cell index')
        if np.any(lo==hi):
            raise ValueError('Self-loop in pressure graph')
        lo, hi = np.minimum(lo,hi).astype(np.int32), np.maximum(lo,hi).astype(np.int32)
        self.permutation = None
        if np.any(lo[1:]<lo[:-1]):
            self.permutation = np.argsort(lo, kind='stable')
            lo, hi = lo[self.permutation], hi[self.permutation]
        self.call = lib.call
        self.levels = [_Grid(lo, hi, n)]
        self.d, self.y, self.state = _floats(n), _floats(n), _floats(8)
        self.factor = None

    def _setup(self, diag, weights, boundary):
        f = self.levels[0]
        if self.permutation is None:
            f.w[:] = weights
        else:
            np.take(weights,self.permutation,out=f.w)
        if boundary is not None:
            f.g[:] = _field(boundary,f.n)
        self.call('pr_ground', f.off,f.col,f.w,diag,1 if boundary is None else 2,f.g,f.inv)
        k = 0
        while f.n > DIRECT:
            if k+1 == len(self.levels):
                self.levels.append(f.aggregate(self.call))
            c = self.levels[k+1]
            self.call('pr_coarsen',f.group,f.edges,f.w,f.g,c.w,c.g)
            self.call('pr_ground',c.off,c.col,c.w,diag,0,c.g,c.inv)
            k, f = k+1, c
        if self.factor is None:
            self.factor = _floats(f.n*f.n)
        self.call('pr_factor',f.off,f.col,f.w,f.g,self.factor)

    def _cycle(self):
        grids = self.levels
        for k in range(len(grids)-1):
            f, c = grids[k:k+2]
            self.call('pr_down',f.off,f.col,f.w,f.inv,f.group,f.b,f.x,c.b)
        self.call('pr_direct',self.factor,grids[-1].b,grids[-1].x)
        for k in range(len(grids)-2,-1,-1):
            f, c = grids[k:k+2]
            self.call('pr_up',f.off,f.col,f.w,f.inv,f.group,f.b,c.x,f.x,f.lower)

    def solve(self, diag, weights, rhs, p, boundary=None, max_cycles=24):
        f = self.levels[0]
        for a in (diag,rhs,p):
            _field(a,f.n)
        _field(weights,len(f.col))
        if not p.flags.writeable or any(np.shares_memory(p, a) for a in (diag,rhs,weights,boundary)
                                        if a is not None):
            raise ValueError('Pressure needs an independent writable result array')
        if not isinstance(max_cycles,int) or max_cycles<1:
            raise ValueError('Invalid PCG iteration cap')
        self._setup(diag,weights,boundary)
        s = self.state
        op = f.off,f.col,f.w,f.g
        self.call('pr_residual',*op,rhs,p,1,f.b,self.y,s)
        cycles = restarts = 0
        fresh = 1
        while not s[7] and cycles < max_cycles:
            self._cycle()
            self.call('pr_direction',*op,f.b,f.x,fresh,self.d,self.y,s)
            self.call('pr_update',self.d,self.y,p,f.b,s)
            cycles += 1
            fresh = 0
            if s[7] or cycles == max_cycles:
                # Recursive PCG residuals lose low-order bits. Check against
                # the actual FP32 field before accepting any convergence.
                self.call('pr_residual',*op,rhs,p,0,f.b,self.y,s)
                if not s[7] and cycles < max_cycles:
                    fresh = 1
                    restarts += 1
        return dict(cycles=cycles, initial=s[1].item(), final=s[2].item(),
                    relative=s[5].item(), converged=bool(s[7]), target=s[6].item(),
                    levels=len(self.levels), restarts=restarts)
