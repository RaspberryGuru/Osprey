"""Gate the benchmark with small real OpenFOAM runs and two evolving snapshots."""
from pathlib import Path
from time import monotonic
import numpy as np
from blood.export import export
import flow
import test_flow
import airframe as air
import pop517
import score517 as score
from store517 import put


def snapshots(rt, job, steps, dest):
    frames = []
    for n in (steps//2, steps):
        print(f'  exporting step {n} for native Blood', flush=True)
        frames.append(export(job/'case', n, dest/'blood'/f'{n:04d}.bin', env=rt.foam_env))
    return frames


def smoke(rt, scratch, dest):
    print('Powered duct · 288 cells · solver plumbing only', flush=True)
    tests = {}
    for tag, angle, steps, source, adaptive in [
            ('snapshot', 2., 40, None, False),
            ('center', 2., 320, None, False),
            ('reference', 2.75, 320, None, False),
            ('trial', 2.75, 320, scratch/'center', True)]:
        job = scratch/tag
        args = test_flow.duct(rt, job, alpha=angle)
        out = flow.solve(rt, job, steps, source=source, adaptive=adaptive, capture=tag=='snapshot')
        rt.check_log((job/'solve.log').read_text(), *args)
        if tag == 'snapshot':
            frames = snapshots(rt, job, steps, dest)
        if steps == 320:
            tail = np.asarray(out['trace'])[-80:, [1,2,5]].mean(axis=0)
            tests[tag] = dict(mean=tail.tolist(), steps=out['steps'], flow=out['flow'])
        put(dest/(tag+'.json.gz'), out)
    diff = np.subtract(tests['trial']['mean'], tests['reference']['mean'])
    print('  warm vs fixed · ΔL, ΔD, ΔMy', diff, flush=True)
    note = tests['trial']['flow']
    if (not note['warm_used'] or not note['settled'] or tests['trial']['steps'] >= 320 or
            not np.isfinite(diff).all() or np.any(abs(diff) > 1.e-6)):
        raise RuntimeError(f'Duct warm-start comparison failed · {note}')
    return dict(duct=tests, delta=diff.tolist(), frames=frames)


def pilot(rt, scratch, dest, lease):
    """A fresh G025 at 15 m/s. The short fields have no trim or rank meaning."""
    design = pop517.baseline()
    start = monotonic()
    base, neutral = air.grid(rt, scratch, dest, design, lease)
    print(f"  G025 · {neutral['cells']:,} cells · 8 SIMPLE iterations", flush=True)
    initial = score.START.copy()
    job = scratch/'live'
    meta, power = air.prepare(rt, job, base, neutral, design, initial)
    out = flow.solve(rt, job, 8, capture=True)
    air.audit(rt, job, power)
    put(dest/'live.json.gz', out)
    frames = snapshots(rt, job, 8, dest)
    air.save_gallery(job, dest, design, 8, meta)
    air.cache.save_trim(job, base, meta, initial[1], initial[2])
    (job/'case/constant/polyMesh').symlink_to(base/'private-trim/polyMesh', target_is_directory=True)
    probe = scratch/'a_low'
    _, point = air.panel(initial)[0]
    _, p = air.prepare(rt, probe, base, neutral, design, point, True)
    warm = flow.solve(rt, probe, 8, source=job)
    air.audit(rt, probe, p)
    put(dest/'a_low.json.gz', warm)
    if not warm['flow']['warm_used']:
        raise RuntimeError('G025 pilot could not reuse the centre · '+str(warm['flow']['fallback_reason']))
    return dict(aircraft=design['id'], cells=neutral['cells'], frames=frames,
                standard_mesh=meta['standard_ok'], extended_mesh=meta['extended_ok'],
                warm=warm['flow'], pilot_s=monotonic()-start,
                pressure_errors_N=[x['final_force_max_error_N'] for x in (out,warm)])
