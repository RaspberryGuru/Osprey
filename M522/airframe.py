"""Same cruise workload in both arms, including geometry, actuator disk and gallery."""
from pathlib import Path
from time import monotonic
import tempfile

import campaign517 as campaign
import flow
import make_proxy
import mesh517 as mesh
import particle_capture
import passage87
import pictures517
import pipeline520 as cache
import powered
import score517 as score
from store517 import atomic, put

from metrics import summarize

STEPS = 320


def grid(rt, scratch, dest, design, lease):
    # Use the original geometry builder and all its surface, disk, wall and passage gates.
    runner = campaign.Campaign(dest, scratch, dict(count=32, steps=STEPS), 'M522', rt)
    runner.local, runner.guard = scratch, lease
    return runner.fresh(design, dest)


def prepare(rt, job, base, neutral, design, op, probe=False):
    alpha, delta, thrust = op
    meta = cache.restore_trim(job, base, neutral, delta, thrust, mesh.home/'base') if probe else None
    if meta is None:
        meta = mesh.prepare(job, rt.foam_env, 'trim', baseline=base, degrees=delta)
    if not meta['standard_ok'] or meta['cells'] != neutral['cells']:
        raise mesh.MeshReject('Invalid trim mesh')
    meta['neutral_hash'] = neutral['points_sha256']
    campaign.save_json(job/'op.json', dict(alpha=alpha, delta=delta, T=thrust))
    power = powered.install(job, base, design['p'], thrust, install_source=rt.install_source)
    meta['disk_audit'] = power['disk']
    return meta, power


def audit(rt, job, power):
    return rt.check_log((job/'solve.log').read_text(), power['source'], power['expected'])


def save_gallery(job, dest, design, step, meta):
    pictures517.render(job/'case', step, 15, job/'images', design['id'], design['p'])
    for name in ('pressure.webp', 'wake.webp'):
        atomic(dest/name, (job/'images'/name).read_bytes())
    atomic(dest/'paths.json', particle_capture.capture(job, design['id'], step, meta))


def panel(op):
    a, e, t = op
    gap = min(2., 6.-abs(e))
    probes = [('a_low', [a-.75, e, t]), ('a_high', [a+.75, e, t])]
    if gap >= .5:
        probes += [('e_low', [a, e-gap, t]), ('e_high', [a, e+gap, t])]
    return probes


def evaluation(rt, scratch, dest, design, experimental, exclude, lease):
    """Timed serial, independent evaluation. No access to the other arm's result."""
    import predict
    start = monotonic()
    dest.mkdir(parents=True)
    campaign.save_json(dest/'parameters.json', design)
    base, neutral = grid(rt, scratch, dest, design, lease)
    grid_seconds = monotonic()-start
    mass = powered.load(base/'mass.json')
    model = powered.load(base/'model.json')
    cid = design['id']
    initial = score.START.copy()
    guess = dict(accepted=False, reason='fixed reference')
    if experimental and cid != 'G025':
        initial, guess = predict.propose(design, mass=mass, exclude=exclude)
    campaign.save_json(dest/'seed.json', dict(op=initial, prediction=guess))
    records = []
    print(f"  {neutral['cells']:,} cells · first trim {initial} · {guess['reason']}", flush=True)

    def condition(job, tag, op, source=None):
        lease.check()
        t0 = monotonic()
        angle_probe = tag.startswith('a_')
        meta, power = prepare(rt, job, base, neutral, design, op, angle_probe)
        prep = monotonic()-t0
        last = 0

        def progress(n):
            nonlocal last
            if n >= last+40:
                print(f'  {tag} · {n}/{STEPS} · {monotonic()-t0:.1f} s', flush=True)
                last = n

        if experimental:
            out = flow.solve(rt, job, STEPS, source if angle_probe else None,
                             adaptive=True, progress=progress)
            note = out['flow']
        else:
            # Exactly the production solver invocation. No extra field exports or restarts.
            out = rt.solve(job, 'trim', STEPS, progress)
            check = flow._check(out, (job/'solve.log').read_text())
            note = dict(warm_requested=False, warm_used=False, adaptive=False,
                        settled=check['settled'], checks=[check], fallback_reason=None,
                        fallback_seconds=0., total_seconds=out['solver_seconds'])
        power['measured'] = audit(rt, job, power)
        stats = score.balance(summarize(out['trace'], out['steps']), op, mass,
                              powered.hub(design['p'])[2])
        passage = None
        if tag.startswith('center') and design['p']['duct'] in ('nose', 'twin', 'scoop'):
            passage = passage87.measure(base, job, model, out['steps'])
            if passage is None:
                raise RuntimeError('Missing duct measurement')
        put(dest/(tag+'.json.gz'), dict(mesh=meta, solver=out, loads=stats,
                                         power=power, passage=passage, flow=note))
        records.append(dict(tag=tag, op=op, steps=out['steps'], loads=stats,
                            mesh=meta['points_sha256'], extended_ok=meta['extended_ok'],
                            pressure_error_N=out.get('final_force_max_error_N'),
                            pressure_moment_error_Nm=out.get('final_moment_max_error_Nm'),
                            peak_local=out.get('peak_local'),
                            prepare_s=prep, elapsed_s=monotonic()-t0, **note))
        label = 'settled' if note['settled'] else 'cap · unresolved'
        if note['fallback_reason']:
            print('  cold retry ·', note['fallback_reason'], flush=True)
        print(f"  {tag} · {label} · {out['steps']} it · {note['total_seconds']:.1f} s"
              f" · residuals {', '.join(f'{r:+.5f}' for r in stats['residual'])}", flush=True)
        return stats, meta, power, passage

    op = initial
    history = []
    # The centre remains alive until both AoA probes have read the original fields.
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        for i in range(4):
            center = Path(tmp)/f'center{i}'
            loads, meta, power, passage = condition(center, center.name, op)
            history.append(loads)
            nxt = score.advance(history)
            if loads['balanced'] or i == 3 or max(abs(u-v) for u, v in zip(op, nxt)) < 1e-5:
                break
            op = nxt
        center_record = len(records)-1
        if passage and passage['flow_status'] in ('unresolved', 'flow imbalance'):
            raise mesh.MeshReject('Unreliable duct mass flux')
        t0 = monotonic()
        save_gallery(center, dest, design, loads['steps'], meta)
        gallery_seconds = monotonic()-t0
        tests = {'cruise': loads}
        if loads['balanced'] or cid == 'G025':
            cache.save_trim(center, base, meta, op[1], op[2])
            # M5.20 moves the verified mesh to its private cache. Link back for
            # source fingerprinting. Each probe still gets its own physical copy.
            if experimental:
                (center/'case/constant/polyMesh').symlink_to(base/'private-trim/polyMesh',
                                                            target_is_directory=True)
            for tag, point in panel(op):
                with tempfile.TemporaryDirectory(dir=scratch) as work:
                    tests[tag] = condition(Path(work)/tag, tag, point, center)[0]

    try:
        layout = make_proxy.measure(make_proxy.profile(model))
    except ValueError:
        layout = None
    extended = all(r['extended_ok'] for r in records[center_record:])
    row = score.rank(campaign.small(design), tests, mass, layout, power['motor']['total'], extended)
    if passage and passage['mass_g_s'] < 0:
        row['flags'].append('reverse duct flow')
    lease.check()
    return dict(row=row, attempts=len(history), grid_s=grid_seconds, gallery_s=gallery_seconds,
                prediction=guess, conditions=records, passage=passage, mass_g=mass['g'], cg_mm=mass['cg'],
                neutral=neutral['points_sha256'], cells=neutral['cells'], seconds=monotonic()-start)
