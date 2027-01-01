"""Reusable storage and dispatch. All matrix and field math runs in Blood."""
import numpy as np


class Buffer:
    def __init__(self, lib, m):
        self.off = np.empty(m.n+1, np.int32)
        self.col = np.empty(2*m.ni, np.int32)
        self.edge = np.empty_like(self.col)
        self.zeros = np.zeros(m.n, np.int32)
        self.work = np.empty(9*m.n, np.float32)
        self.coeff = np.empty(2*m.ni, np.float32)
        lib.call('fv_index', m.owner, m.neighbour, self.off, self.col, self.edge,
                 np.empty_like(self.zeros))


def buffers(lib, m):
    if not hasattr(lib, 'mesh_cache') or lib.mesh_cache[0] is not m:
        lib.mesh_cache = (m, Buffer(lib, m))
    return lib.mesh_cache[1]


def gradient(lib, m, field, grad):
    dim = grad.size // (3*m.n)
    lib.call('fv_gradient', dim, m.owner, m.neighbour, m.face, m.cell, field, grad,
             buffers(lib,m).work[:grad.size])


def sgs(lib, m, field, diag, rhs, wall=None):
    b = buffers(lib,m)
    dim = diag.size // m.n
    count = np.empty(dim, np.int32)
    lib.call('fv_sgs', dim, b.off, b.col, b.edge, b.coeff, diag, rhs,
             b.zeros if wall is None else wall, field, count)
    return count.tolist()


def scalar(lib, m, field, grad, diff, phi, diag, rhs, relax, wall=None):
    lib.call('fv_scalar', m.owner, m.neighbour, m.patch, m.face, field, grad,
             diff, phi, float(relax), diag, rhs, buffers(lib,m).coeff,buffers(lib,m).work[:m.n])
    return sgs(lib, m, field, diag, rhs, wall)[0]
