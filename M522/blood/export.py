"""Docker side of the M5.22.5 gate. No archived mesh or field dimensions.

Only the symmetric, powered v1912 case with the M5.20 boundary scheme is
supported. Work on a private copy so the solver can keep its own fields.
"""
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
import tempfile

import numpy as np


def _list(data, width=1, dtype='<f8', start=0):
    marker = re.compile(rb'\n(\d+)\n\(').search(data, start)
    if not marker or b'LSB;label=32;scalar=64' not in data[:1200]:
        raise ValueError('Expected v1912 binary FP64, 32-bit labels')
    offset = marker.end()
    values = np.frombuffer(data, dtype, int(marker[1])*width, offset)
    if data[offset+values.nbytes:offset+values.nbytes+1] != b')':
        raise ValueError('Unexpected OpenFOAM list layout')
    return (values if width == 1 else values.reshape(-1, width)), offset


def _field(path, width=1):
    return _list(path.read_bytes(), width)[0]


def _post(case, step, environ, *args):
    env = (os.environ if environ is None else environ).copy()
    env.pop('PWD', None)
    command = ['postProcess', '-time', str(step), *args]
    run = subprocess.run(command, cwd=case, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=180)
    if run.returncode:
        raise RuntimeError(f'{command} failed\n{run.stdout[-1200:].decode(errors="replace")}')


def _patches(poly, t, internal, total):
    patches = (poly/'boundary').read_text()
    p, u = ((t/key).read_bytes().split(b'boundaryField')[-1].decode() for key in ('p', 'U'))
    out = {}
    cursor = internal
    for name, pkind, ukind in [('far','zeroGradient','fixedValue'),
                               ('outlet','fixedValue','zeroGradient'),
                               ('mid','symmetry','symmetry'),
                               ('body','zeroGradient','noSlip')]:
        pattern = r'\b'+name+r'\s*\{([^{}]*)\}'
        mesh, pb, ub = (re.search(pattern, text)[1] for text in (patches, p, u))
        count = int(re.search(r'nFaces\s+(\d+);', mesh)[1])
        if (int(re.search(r'startFace\s+(\d+);', mesh)[1]) != cursor or count <= 0
                or not re.search(r'type\s+'+pkind+r';', pb)
                or not re.search(r'type\s+'+ukind+r';', ub)):
            raise ValueError(f'Unsupported half-mesh boundary {name}')
        if name == 'outlet' and not re.search(r'value\s+uniform\s+0;', pb):
            raise ValueError('Expected zero pressure at outlet')
        if name == 'far':
            far = np.fromstring(re.search(r'value\s+uniform\s+\(([^)]+)\)', ub)[1], sep=' ')
            if far.shape != (3,):
                raise ValueError('Expected uniform far velocity')
        out[name] = slice(cursor-internal, cursor-internal+count)
        cursor += count
    if cursor != total:
        raise ValueError('Unrecognised boundary faces')
    return out, far


def _reference(case, step, owner, neighbour, patches, u, env):
    """OpenFOAM div(phi U_upwind) - U div(phi), independent of Blood CSR.

    v1912's div function accepts one field. Construct three oriented face
    fields in native ordering. For uncoupled boundary faces use OpenFOAM's
    own interpolated values, ignoring its linear *internal* interpolation.
    """
    t = case/str(step)
    (case/'system/convDict').write_text("""FoamFile
{ version 2.0; format ascii; class dictionary; object convDict; }
functions {
    Uface { type surfaceInterpolate; libs ("libfieldFunctionObjects.so"); fields ((U Uface)); }
}
""")
    _post(case, step, env, '-fields', '(U phi)', '-dict', 'system/convDict')
    data = (t/'phi').read_bytes()
    ph, a = _list(data)
    far, b = _list(data, start=a+ph.nbytes)
    outlet, c = _list(data, start=b+far.nbytes)
    if (len(ph) != len(neighbour) or len(far) != patches['far'].stop
            or len(far)+len(outlet) != patches['outlet'].stop
            or len(re.findall(rb'value\s+uniform\s+0;', data[c+outlet.nbytes:])) != 2):
        raise ValueError('Expected far and outlet phi and zero mid/body flux')
    internal_u = u[np.where(ph > 0, owner[:len(ph)], neighbour)]
    surface = (t/'Uface').read_bytes()
    boundary = surface.index(b'boundaryField')
    far_u = re.search(rb'far\s*\{[^}]*value\s+uniform\s*\(([^)]+)\)', surface[boundary:])
    far_u = np.fromstring(far_u[1].decode(), sep=' ')
    outlet_u = _list(surface, 3, start=boundary)[0]
    if outlet_u.shape != (len(outlet),3) or far_u.shape != (3,):
        raise ValueError('Unexpected boundary velocity dimensions')
    for j, axis in enumerate('XYZ'):
        content = bytearray(data)
        for pos, values in ((a, ph*internal_u[:,j]), (b, far*far_u[j]), (c, outlet*outlet_u[:,j])):
            content[pos:pos+values.nbytes] = values.astype('<f8', copy=False).tobytes()
        name = 'mom'+axis
        content = re.sub(rb'object\s+phi;', b'object '+name.encode()+b';', content, count=1)
        content = content.replace(b'[0 3 -1 0 0 0 0]', b'[0 4 -2 0 0 0 0]', 1)
        (t/name).write_bytes(content)

    _post(case, step, env, '-funcs', '(div(phi) div(momX) div(momY) div(momZ))')
    convection = np.column_stack([_field(t/f'div(mom{axis})') for axis in 'XYZ'])
    convection -= _field(t/'div(phi)')[:,None] * u
    grad_u = _field(t/'grad(U)',9).reshape(-1,3,3).transpose(0,2,1).reshape(-1,9)
    ref = np.column_stack((_field(t/'grad(p)',3), grad_u, convection))
    # In bounded form the zero-gradient velocity outlet cancels identically.
    flux = np.zeros(len(owner))
    flux[:len(ph)] = ph
    flux[len(ph):len(ph)+len(far)] = far
    return ref, flux


def _polygons(poly, nf):
    """Oriented area and area-weighted centroid of each polygonal face."""
    points = _field(poly/'points', 3)
    buf = (poly/'faces').read_bytes()
    off, pos = _list(buf, dtype='<i4')
    ids = _list(buf, dtype='<i4', start=pos+off.nbytes)[0]
    if (len(off) != nf+1 or off[-1] != len(ids) or off[0] != 0 or np.diff(off).min() < 3
            or ids.min() < 0 or ids.max() >= len(points)):
        raise ValueError('Bad face addressing')
    sf, cf = np.empty((nf,3)), np.empty((nf,3))
    for a in range(0, nf, 64000):
        b = min(a+64000, nf)
        corners = points[ids[off[a]:off[b]]]
        idx = off[a:b+1] - off[a]
        width = np.diff(idx)
        nxt = np.roll(corners, -1, axis=0)
        nxt[idx[1:]-1] = corners[idx[:-1]]
        ref = np.add.reduceat(corners, idx[:-1], axis=0)/width[:,None]
        ref = np.repeat(ref, width, axis=0)
        cross = np.cross(corners-ref, nxt-ref)
        sf[a:b] = .5*np.add.reduceat(cross, idx[:-1], axis=0)
        area = np.linalg.norm(cross, axis=1)[:,None]
        cf[a:b] = (np.add.reduceat((corners+nxt+ref)*area, idx[:-1], axis=0)
                   / (3*np.add.reduceat(area, idx[:-1], axis=0)))
    return sf, cf


def _rows(poly, t, own, nei, state, flux):
    """Stable directed-cell traversal, owners first and neighbours second."""
    c = _field(t/'C', 3)
    vol = _field(t/'V')
    n, nf, ni = len(c), len(own), len(nei)
    if len(vol) != n or vol.min() <= 0 or state.shape != (4,n+nf-ni):
        raise ValueError('Invalid cell geometry')
    area, face = _polygons(poly, nf)
    od = np.abs(np.einsum('ij,ij->i',area[:ni],face[:ni]-c[own[:ni]]))
    nd = np.abs(np.einsum('ij,ij->i',area[:ni],c[nei]-face[:ni]))
    weights = nd/(nd+od)
    src = np.concatenate([own,nei])
    order = np.argsort(src, kind='stable')
    off = np.r_[0,np.cumsum(np.bincount(src,minlength=n))].astype('<i4')
    dst = np.concatenate([nei,np.arange(n,n+nf-ni,dtype='<i4'),own[:ni]])[order]
    coeff = np.empty((nf+ni,4))
    coeff[:nf,:3], coeff[nf:,:3] = area, -area[:ni]
    coeff[:ni,3], coeff[ni:nf,3], coeff[nf:,3] = weights, 0., 1-weights
    delta = np.concatenate([face-c[own],face[:ni]-c[nei]])[order]
    return off, dst, coeff[order], delta, 1./vol, np.r_[flux, -flux[:ni]][order]


def _pack(case, step, dest, env):
    t, poly = case/str(step), case/'constant/polyMesh'
    p, u = _field(t/'p'), _field(t/'U', 3)
    own, nei = (_list((poly/key).read_bytes(), dtype='<i4')[0] for key in ('owner','neighbour'))
    n, nf, ni = len(p), len(own), len(nei)
    if (len(u) != n or not 0 < ni < nf or nf+ni >= 2**31 or n+nf-ni >= 2**31
            or min(own.min(),nei.min()) < 0 or max(own.max(),nei.max()) >= n):
        raise ValueError('Invalid field or mesh dimensions')
    patches, far = _patches(poly, t, ni, nf)
    wall = own[ni:]
    gp, gu = p[wall], u[wall]
    gp[patches['outlet']] = 0.
    gu[patches['far']] = far
    gu[patches['mid'],1] = 0.  # y=0 symmetry plane
    gu[patches['body']] = 0.
    state = np.vstack((np.r_[p,gp], np.vstack((u,gu)).T))
    ref, flux = _reference(case, step, own, nei, patches, u, env)
    rows = _rows(poly, t, own, nei, state, flux)
    if ref.shape != (n,15):
        raise ValueError('Invalid OpenFOAM reference dimensions')
    temp = dest.with_suffix('.part')
    try:
        with temp.open('xb') as out:
            out.write(struct.pack('<8s4i', b'OSPREY22', step, n, nf+ni, n+nf-ni))
            for a in (*rows[:2], np.zeros((n+1+nf+ni)%2, '<i4'), *rows[2:], state, ref):
                if a.dtype not in (np.dtype('<i4'), np.dtype('<f8')) or not np.isfinite(a).all():
                    raise ValueError('Non-finite data or unexpected precision')
                np.ascontiguousarray(a).tofile(out)
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)
    return dict(step=step, cells=n, directed_faces=nf+ni, bytes=dest.stat().st_size)


def export(case, step, dest, env=None):
    """Export one fresh solver checkpoint to a host-mounted .bin file."""
    case, dest = Path(case).resolve(), Path(dest)
    if not 0 < step < 2**31 or dest.suffix != '.bin':
        raise ValueError('Expected a positive SIMPLE step and a .bin destination')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='osprey522-') as folder:
        work = Path(folder)
        (work/'constant').symlink_to(case/'constant', target_is_directory=True)
        shutil.copytree(case/'system', work/'system')
        schemes = (work/'system/fvSchemes').read_text()
        if ('div(phi,U) bounded Gauss upwind;' not in schemes or
                'default cellLimited Gauss linear 1;' not in schemes):
            raise ValueError('Unsupported convection or gradient scheme')
        (work/str(step)).mkdir()
        for key in ('p','U','phi'):
            shutil.copyfile(case/str(step)/key, work/str(step)/key)
        _post(work, step, env, '-funcs', '(writeCellCentres writeCellVolumes grad(p) grad(U))')
        return _pack(work, step, dest, env)
