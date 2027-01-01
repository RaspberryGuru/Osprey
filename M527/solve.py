"""Osprey M5.27. Host handles IO, allocating contiguous buffers and dispatch only."""
from pathlib import Path
from time import monotonic
import json
import re
import numpy as np
import bindings
import case_inputs
import geometry
import pressure
import sst
import transport

REAL = np.float32


def uniform(case, key):
    data = (case/'0'/key).read_text()
    m = re.search(r'internalField\s+uniform\s+([^;]+);',data)
    if not m:
        raise ValueError('A cold uniform field is required for '+key)
    return np.array(m[1].strip('() ').split(), dtype=REAL)


def disk(case, n):
    b = (case/'constant/diskAcceleration').read_bytes()
    head = re.search(rb'internalField\s+nonuniform\s+List<vector>\s+(\d+)\s*\(',b[:2048])
    if (not head or b'LSB;label=32;scalar=64' not in b[:512] or int(head[1]) != n
            or b[head.end()+24*n:head.end()+24*n+1] != b')'):
        raise ValueError('Unexpected actuator disk format')
    return np.frombuffer(b, dtype='<f8', offset=head.end(), count=3*n).astype(REAL)


class Simple:
    def __init__(self, lib, root, wave=True, *, mesh=None):
        case = root/'case'
        case_inputs.check(case)
        self.lib = lib
        self.m = m = geometry.load(lib,case,wave=wave) if mesh is None else mesh
        n = m.n
        nv = n+m.nf-m.ni
        self.src = disk(case, n)
        if not np.isfinite(self.src).all():
            raise ValueError('Nonfinite disk source')
        cg = json.loads((root/'mass.json').read_text())['cg']
        v = uniform(case,'U')
        self.reference = np.array([*cg,*v], dtype=REAL)
        if self.reference.size != 6 or v[1] != 0 or not np.isfinite(self.reference).all():
            raise ValueError('Expected an axial half-domain case')
        self.u = np.tile(v,nv)
        self.k, self.omega, self.nut, self.p = (
            np.full(nv,uniform(case,k).item(),dtype=REAL) for k in ('k','omega','nut','p'))
        self.gu = np.empty(9*n,REAL)
        self.gp = np.empty(3*n,REAL)
        self.phi, self.conduct = (np.empty(m.nf,REAL) for _ in range(2))
        self.h, self.diag, self.rhs = (np.empty(3*n,REAL) for _ in range(3))
        self.r, self.extra, self.pdiag, self.ground, self.b, self.old, self.mass = (
            np.empty(n,REAL) for _ in range(7))
        self.loads = np.empty(10,REAL)
        self.boundary()
        lib.call('fv_initial',m.owner,m.neighbour,m.face,n,self.u,self.phi)
        transport.gradient(lib,m,self.u,self.gu)
        transport.gradient(lib,m,self.p,self.gp)
        self.turbulence = sst.SST(lib,m,self)
        self.coupled = pressure.Pressure(lib,m.owner,m.neighbour,n)

        self.device = None

    def boundary(self):
        m = self.m
        self.lib.call('fv_boundary',m.owner,m.patch,m.n,m.ni,self.u,self.p)

    def step(self):
        lib,m = self.lib,self.m
        start = monotonic()
        coeff = transport.buffers(lib,m).coeff
        lib.call('fv_momentum',m.owner,m.neighbour,m.patch,m.face,m.cell,self.u,self.gu,
                 self.gp,self.phi,self.nut,self.src,coeff,self.diag,self.rhs,self.r,self.extra)
        nu = transport.sgs(lib,m,self.u,self.diag,self.rhs)
        lib.call('fv_h',m.owner,m.neighbour,m.cell,coeff,self.diag,self.rhs,self.u,self.gp,self.r,self.h)
        lib.call('fv_poisson',m.owner,m.neighbour,m.patch,m.face,self.u,self.h,self.r,self.p,
                 self.gp,self.phi,self.conduct,self.pdiag,self.ground,self.b)
        self.old[:] = self.p[:m.n]
        before = monotonic()
        stats = (self.device or self.coupled).solve(self.pdiag,self.conduct[:m.ni],self.b,self.p[:m.n],boundary=self.ground)
        after = monotonic()
        lib.call('fv_correct',m.owner,m.neighbour,m.patch,self.conduct,self.old,self.phi,self.p,self.mass)
        gradient = self.device.gradient if self.device else transport.gradient
        converted = monotonic()
        gradient(lib,m,self.p,self.gp)
        limited = monotonic()
        lib.call('fv_velocity',self.h,self.r,self.gp,self.u)
        self.boundary()
        corrected = monotonic()
        gradient(lib,m,self.u,self.gu)
        refreshed = monotonic()
        nw,nk=self.turbulence.correct(k_ready=self.device is not None)
        transported = monotonic()
        lib.call('fv_loads',m.owner,m.patch,m.face,m.cell,self.u,self.gu,self.p,self.nut,
                 self.mass,self.reference,self.loads)
        end = monotonic()
        breakdown = dict(assembly=before-start,pressure=after-before,flux=converted-after,
                         grad_p=limited-converted,velocity=corrected-limited,grad_U=refreshed-corrected,
                         turbulence=transported-refreshed,loads=end-transported)
        return dict(stages_s=breakdown,loads=self.loads.tolist(),pressure=stats,sweeps=nu+[nw,nk],
                    seconds=[before-start,after-before,end-after])
