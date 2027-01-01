"""One-equation-at-a-time host dispatch for the FP32 SST kernels."""
import numpy as np


class SST:
    """The caller supplies fixed far-field ghosts, initial k/omega and current grad(U)."""

    def __init__(self, lib, m, s):
        self.lib, self.m, self.s = lib, m, s
        n, nv = m.n, m.n + m.nf - m.ni
        self.gk, self.gw = (np.empty(3*n, np.float32) for _ in range(2))
        self.dk, self.dw = (np.empty(nv, np.float32) for _ in range(2))
        self.diag, self.rhs, self.div, self.strain, self.base, self.prod = (
            np.empty(n, np.float32) for _ in range(6))
        self.wall = np.empty(n, np.int32)
        self._bound(s.k)
        self._bound(s.omega)
        self._viscosity()

    def _viscosity(self):
        m, s = self.m, self.s
        self.lib.call('sst_viscosity', m.owner, m.patch, m.cell, m.face, s.u, s.gu,
                      s.k, s.omega, s.nut)

    def _bound(self, field):
        m = self.m
        self.lib.call('sst_bound', m.owner, m.neighbour, m.patch, m.face,
                      field, self.diag, self.rhs)

    def correct(self, k_ready=False):
        import transport
        lib, m, s = self.lib, self.m, self.s
        lib.call('sst_production', m.owner, m.neighbour, m.patch, m.face, m.cell,
                 s.u, s.gu, s.phi, s.k, s.omega, s.nut, self.wall,
                 self.div, self.strain, self.base, self.prod)
        if not k_ready:
            transport.gradient(lib, m, s.k, self.gk)
        transport.gradient(lib, m, s.omega, self.gw)
        lib.call('sst_frequency', m.owner, m.patch, m.cell, m.face, s.k, s.omega, s.nut,
                 self.gk, self.gw, self.strain, self.base, self.div, self.dk,
                 self.dw, self.diag, self.rhs)
        nw = transport.scalar(lib, m, s.omega, self.gw, self.dw, s.phi,
                              self.diag, self.rhs, 0.6, wall=self.wall)
        self._bound(s.omega)
        lib.call('sst_energy', m.cell, s.k, s.omega, self.prod, self.div,
                 self.diag, self.rhs)
        nk = transport.scalar(lib, m, s.k, self.gk, self.dk, s.phi, self.diag,
                              self.rhs, 0.6)
        self._bound(s.k)
        self._viscosity()
        return nw, nk
