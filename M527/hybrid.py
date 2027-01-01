"""One case, one GPU lane. Blood owns the outer iteration and the residual gate."""
import numpy as np
from time import perf_counter as now
import transport


def geometry(m):
    n, ni, nf = m.n, m.ni, m.nf
    # Match native face traversal within each cell, including ghosts.
    rows = np.r_[m.owner, m.neighbour]
    ids = np.r_[2*np.arange(nf), 2*np.arange(ni)+1]
    cell = np.r_[m.neighbour, np.arange(n, n+nf-ni), m.owner[:ni]]
    order = np.argsort(rows, kind='stable')
    shape = m.face.reshape(-1, 12)
    face = np.zeros((nf, 8), np.float32)
    face[:, :3], face[:ni, 3], face[:, 4:7] = shape[:, :3], shape[:ni, 7], shape[:, 4:7]
    return dict(offset=np.r_[0, np.cumsum(np.bincount(rows, minlength=n))].astype(np.int32),
                edge=np.column_stack([cell, ids])[order].astype(np.int32),
                face=face, cell=m.cell.reshape(-1, 5)[:, :4].copy())


class Hybrid:
    def __init__(self, case, rpc, adaptive):
        self.case, self.rpc, self.adaptive = case, rpc, adaptive
        self.loaded = False
        self.times = dict(gp=[], gu=[])
        self.scratch = np.empty(3*case.m.n, np.float32)
        self.count = 0
        self.restarted = False

    def prepare(self, levels):
        static = geometry(self.case.m)
        for i, grid in enumerate(levels[:-1]):
            for key in ('off','col','group'):
                static[str(i)+key] = getattr(grid, key)
        self.rpc('mesh', static, 0, sizes=[l.n for l in levels], nv=self.case.p.size)
        self.loaded = True

    def independent(self):
        # SST production changes omega at the walls. Only k is safe to advance here.
        a = now()
        s = self.case
        s.lib.call('fv_gradient',1,s.m.owner,s.m.neighbour,s.m.face,s.m.cell,
                   s.k,s.turbulence.gk,self.scratch)
        self.profile['k_s'] = now()-a

    def solve(self, diag, weights, rhs, p, boundary):
        self.count += 1
        self.profile = {}
        solver = self.case.coupled
        s, levels = solver.state, solver.levels
        t = now()
        solver._setup(diag, weights, boundary)
        self.profile['hierarchy_s'] = now()-t
        f = levels[0]
        args = ('pr_residual', f.off, f.col, f.w, f.g, rhs, p)
        solver.call(*args,1,f.b,solver.y,s)
        if not self.loaded:
            t = now()
            self.prepare(levels)
            self.profile['upload_static_s'] = now()-t
        fields = dict(p=p, rhs=rhs, residual=f.b, ground=f.g, factor=solver.factor)
        for i,l in enumerate(levels[:-1]):
            fields[str(i)+'w'] = l.w
            fields[str(i)+'inv'] = l.inv
        trials, total = [], 0
        if s[7]:
            self.independent()
            # A new solve always submits a complete coefficient set.
        while not s[7] and total < 48:
            # Restart from verified native residual if GPU and host reductions disagree.
            t = now()
            result, info = self.rpc('pressure', fields, f.n,
                                    overlap=None if trials else self.independent,
                                    restart=bool(trials), cap=48-total,
                                    normalizer=float(s[0]), target=float(s[6]))
            cycles = info['cycles']
            if type(cycles) is not int or not 1 <= cycles <= 48-total:
                raise ValueError('Invalid PCG report')
            total += cycles
            p[:] = result
            solver.call(*args,0,f.b,solver.y,s)
            trials.append(dict(info, seconds=now()-t, host=float(s[2])))
            fields = dict(p=p, rhs=rhs, residual=f.b)
        return dict(initial=float(s[1]), final=float(s[2]), target=float(s[6]),
                    converged=bool(s[7]), cycles=total, trials=trials, levels=len(levels))

    def gradient(self, lib, m, field, out):
        tag = 'gp' if field is self.case.p else 'gu'
        entries = self.times[tag]
        # Probe end-to-end cost including HTTP and readback. Re-sample periodically.
        probe = len(entries)<2 or self.count%40==0 or self.restarted
        use_gpu = (probe or not self.adaptive or
                   sum(t[0] for t in entries[-2:]) <= sum(t[1] for t in entries[-2:]))
        t = now()
        if use_gpu:
            result, report = self.rpc(tag, dict(x=field),out.size)
            out[:] = result
            meta = dict(report, route='gpu', seconds=now()-t)
            if probe:
                t = now()
                ref = np.empty_like(out)
                transport.gradient(lib,m,field,ref)
                duration = now()-t
                entries.append((meta['seconds'], duration))
                err = np.linalg.norm(out-ref)/max(float(np.linalg.norm(ref)),1e-20)
                meta.update(cpu_s=duration, relative_l2=float(err), audit_s=now()-t)
        else:
            transport.gradient(lib,m,field,out)
            meta = dict(route='cpu', seconds=now()-t)
        self.profile[tag] = meta
