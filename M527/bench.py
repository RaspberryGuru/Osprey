"""G025 timing samples and independent checks against the archived FP64 trace."""
import hashlib
import zipfile
from pathlib import Path
import gc
from time import perf_counter as now
import numpy as np
import bindings, solve, transport, hybrid

DATA = Path('data')
FOAM = np.loadtxt('g025_wave.csv', skiprows=1, delimiter=',')
QSC = 12.442437
TOL = [.10,.05,.004,.0005]


def verify():
    for line in (DATA/'checksums').read_text().splitlines():
        expected,name = line.split()
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=expected:
            raise ValueError('Fixture checksum mismatch '+name)


def restart(sim):
    with np.load(DATA/'late.npz',allow_pickle=False) as checkpoint:
        for name in ['p','u','phi','k','omega','nut']:
            dst,src = getattr(sim,name),checkpoint[name]
            if src.shape!=dst.shape or src.dtype!=dst.dtype or not np.isfinite(src).all():
                raise ValueError('Bad checkpoint '+name)
            dst[:] = src
    transport.gradient(sim.lib,sim.m,sim.u,sim.gu)
    transport.gradient(sim.lib,sim.m,sim.p,sim.gp)


def audit(rows, full):
    hybrid_rows = [r for r in rows if r['kind']=='hybrid']
    steps = [r['step'] for r in hybrid_rows]
    misses = [r['step'] for r in hybrid_rows if not r['pressure']['converged']]
    gradients = [r['profile'][tag]['relative_l2'] for r in hybrid_rows for tag in ('gp','gu')
                 if 'relative_l2' in r['profile'][tag]]
    passed = bool(gradients and max(gradients)<=1e-4 and not misses and
                  all(r['pressure']['converged'] for r in rows))
    vals = np.array([r['loads'][:3] for r in hybrid_rows])
    ref = FOAM[np.array(steps)-1,1:4]
    diff = vals-ref
    report = dict(missed=misses,gradient_max=max(gradients,default=None),
                  sampled_max_abs=np.max(abs(diff),axis=0).tolist())
    if full:
        if steps!=list(range(1,321)):
            raise ValueError('Incomplete validation')
        mean=vals[-80:].mean(axis=0)
        err=diff[-80:].mean(axis=0)
        delta=np.r_[err,err[2]/QSC]
        passed = passed and bool(np.all(abs(delta)<=TOL))
        report.update(mean=mean.tolist(),delta=delta.tolist(),limits=TOL,
                      drift=(mean-vals[-160:-80].mean(axis=0)).tolist(),
                      spread=np.ptp(vals[-80:].reshape(4,20,3).mean(axis=1),axis=0).tolist(),
                      continuity_max_80=max(r['loads'][3] for r in hybrid_rows[-80:]))
    else:
        # Short transient sanity check only. Compare the restarted sample separately.
        passed = passed and steps==[1,2,3,4,241,242,243,244] and bool(
            np.all(abs(diff[0])<[1.2,.55,.14]) and np.all(abs(diff[4:].mean(axis=0))<TOL[:3]))
    report['status']=('SCREEN_PASS' if full else 'SAMPLE_OK') if passed else 'HOLD'
    return report


def run(library, root, mode, adaptive, rpc):
    full = mode=='full'
    rows, setup = [], {}
    for kind in ['blood','hybrid']:
        t=now()
        lib=bindings.Library(library)
        sim=solve.Simple(lib,root)
        setup[kind]=now()-t
        if kind=='hybrid':
            sim.device=hybrid.Hybrid(sim,rpc,adaptive)
        for step in (range(1,321) if full and sim.device else [1,2,3,4,241,242,243,244]):
            if step==241 and not (full and sim.device):
                restart(sim)
            if sim.device:
                sim.device.restarted = not full and step==241
            before=now()
            row=sim.step()
            row.update(step=step,kind=kind,wall=now()-before,
                       profile=sim.device.profile if sim.device else {})
            if not np.all(np.isfinite(row['loads'])):
                raise ArithmeticError('Nonfinite force')
            rows.append(row)
            rpc('row',{},0,row=row)
        del sim, lib
        gc.collect()
    return dict(setup=setup,audit=audit(rows,full))


def unpack(dest):
    verify()
    with zipfile.ZipFile(DATA/'g025.zip') as z:
        z.extractall(dest)
