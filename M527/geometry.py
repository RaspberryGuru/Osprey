"""Import a v1912 LSB/DP/Int32 polyMesh into a single-precision Blood solve.

After the initial point cast all shape, volume and distance arithmetic is in
Blood. Patch identifiers describe the Osprey half mesh, in native face order.
"""
from pathlib import Path
import re
from types import SimpleNamespace

import numpy as np

PATCHES = {'mid': 1, 'far': 2, 'outlet': 3, 'body': 4}


def _array(raw, start=0, points=False):
    header = raw[:1200]
    marker = re.compile(rb'\n(\d+)\n\(').search(raw, start)
    if (not marker or not re.search(rb'format\s+binary;', header)
            or b'LSB;label=32;scalar=64' not in header):
        raise ValueError('Expected binary LSB FP64 OpenFOAM data with 32-bit labels')
    count = int(marker[1]) * (3 if points else 1)
    a = np.frombuffer(raw, '<f8' if points else '<i4', count, marker.end())
    end = marker.end() + a.nbytes
    if raw[end:end+1] != b')':
        raise ValueError('Invalid OpenFOAM list length')
    return (a.astype(np.float32) if points else a.copy()), end + 1


def _patches(path, ni, nf):
    text = path.read_text()
    patch = np.zeros(nf, np.int32)
    for name, block in re.findall(r'\b(\w+)\s*\{([^{}]*)\}', text):
        if name == 'FoamFile':
            continue
        count = re.search(r'\bnFaces\s+(\d+);', block)
        first = re.search(r'\bstartFace\s+(\d+);', block)
        if name not in PATCHES or not count or not first:
            raise ValueError('Unsupported OpenFOAM patch '+name)
        a, b = int(first[1]), int(first[1])+int(count[1])
        if not ni <= a <= b <= nf or np.any(patch[a:b]):
            raise ValueError('Bad patch range for '+name)
        patch[a:b] = PATCHES[name]
    if not np.all(patch[ni:]) or not np.any(patch == 4):
        raise ValueError('Incomplete patch list or no body')
    return patch


def _read(poly):
    owner = _array((poly/'owner').read_bytes())[0]
    neighbour = _array((poly/'neighbour').read_bytes())[0]
    ni, nf = len(neighbour), len(owner)
    if not 0 < ni < nf or owner.min() < 0 or np.any(owner[:ni] >= neighbour):
        raise ValueError('Invalid OpenFOAM face addressing')
    n = int(max(owner.max(), neighbour.max())) + 1
    if n > nf or 12*nf > 2**31-1:
        raise ValueError('Mesh too large or invalid')
    patch = _patches(poly/'boundary', ni, nf)
    raw = (poly/'faces').read_bytes()
    offsets, end = _array(raw)
    vertices, _ = _array(raw, end)
    points = _array((poly/'points').read_bytes(), points=True)[0]
    if (len(offsets) != nf+1 or offsets[0] != 0 or offsets[-1] != len(vertices)
            or np.diff(offsets).min() < 3 or vertices.min() < 0
            or vertices.max() >= len(points)//3 or not np.isfinite(points).all()):
        raise ValueError('Invalid compact face list or vertex coordinates')
    m = SimpleNamespace(n=n, ni=ni, nf=nf, owner=owner, neighbour=neighbour, patch=patch,
                        face=np.empty(nf*12, np.float32), cell=np.empty(n*5, np.float32))
    return m, points, offsets, vertices


def _wave(lib,m,p,off,ids):
    n,ni,nf,npnt=m.n,m.ni,m.nf,p.size//3
    def ints(n):
        return np.empty(n,np.int32)
    lib.call('wall_wave',m.owner,m.neighbour,m.patch,m.face,m.cell,ints(n+1),ints(nf+ni),
             ints(n),ints(n),ints(n),ints(nf),ints(nf),ints(nf),np.empty(nf,np.float32))
    lib.call('wave_correct',m.owner,m.neighbour,m.patch,m.face,m.cell,p,off,ids,
             ints(npnt),ints(npnt+1),ints(npnt),ints(int(off[-1]-off[ni])),ints(n))


def load(lib, case, wave=False):
    m, p, off, ids = _read(Path(case)/'constant/polyMesh')
    lib.call('geo_faces', p, off, ids, m.face)
    lib.call('geo_cells', m.owner, m.neighbour, m.face, m.cell, np.zeros(4*m.n, np.float32))
    if wave:
        _wave(lib,m,p,off,ids)
    else:
        wall = np.flatnonzero(m.patch == 4).astype(np.int32)
        # A complete binary tree with at most four faces per leaf.
        leaves = 1 << (int((len(wall)+3)//4)-1).bit_length()
        lib.call('geo_wall', p, off, ids, m.face, m.cell, wall,
                 np.zeros(4*leaves, np.int32), np.zeros(12*leaves, np.float32))
    if not np.isfinite(m.cell).all() or not np.isfinite(m.face).all():
        raise ValueError('Nonfinite single-precision geometry')
    return m
