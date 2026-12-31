"""Preserve the production 80-step force windows, report speed and equivalence separately."""
from itertools import combinations
import math
import numpy as np
import score517 as score

# Screening policy, set before the benchmark. These are engineering comparison
# limits, not confidence intervals or an estimate of aerodynamic model error.
LIMITS = dict(alpha_deg=.05, elevator_deg=.10, thrust_per_disk_N=.03,
              lift_N=.10, drag_N=.05, pitch_Nm=.004, cm=.0005,
              power_W=1., score_points=.5)
FIELDS = dict(lift_N='lift', drag_N='drag', pitch_Nm='pitch', cm='cm')


def summarize(trace, steps):
    if steps == 320:
        return score.summarize(trace, steps)
    # score517 normally shortens its windows on shorter runs. Keep the original
    # late 80 and preceding 80 actual records on both arms. No extrapolation.
    a = np.asarray(trace, dtype=float)
    if (steps < 160 or a.shape != (steps, 7) or not np.isfinite(a).all()
            or not np.array_equal(a[:, 0], np.arange(1, steps+1))):
        raise score.Unbounded('Incomplete force windows')
    late = a[-80:, 1:]
    m = late.mean(axis=0)
    drift = m - a[-160:-80, 1:].mean(axis=0)
    spread = np.ptp(late.reshape(4, 20, 6).mean(axis=1), axis=0)
    guard = np.maximum.reduce([abs(drift), spread*.5, np.array([.02,.005,.005,.002,.002,.002])])
    if not (.02 < m[1] < 120 and -50 < m[0] < 300 and abs(m[2]) < 130 and max(abs(m[3:])) < 60):
        raise score.Unbounded('Outside broad airframe load bounds')
    if max(guard[0]/max(4, abs(m[0])), guard[1]/max(1, m[1])) > .12 or max(guard[3:]) > 1.:
        raise score.Unbounded('Last two force windows are unbounded')

    def fields(y):
        return dict(zip(score.FIELDS, map(float, y)))
    return dict(**fields(m), guard=fields(guard), drift=fields(drift), spread=fields(spread),
                window=80, steps=steps)


def timing(arm):
    cases = arm['conditions']
    return dict(seconds=arm['seconds'], geometry_s=arm['grid_s'], gallery_s=arm['gallery_s'],
                condition_s=sum(c['elapsed_s'] for c in cases),
                solve_and_checks_s=sum(c['total_seconds'] for c in cases),
                solves=len(cases), trim_solves=arm['attempts'],
                accepted_iterations=sum(c['steps'] for c in cases),
                warm=sum(c['warm_used'] for c in cases),
                cold_retries=sum(bool(c['fallback_reason']) for c in cases),
                rejected_s=sum(c['fallback_seconds'] for c in cases),
                unsettled=[c['tag'] for c in cases if not c['settled']])


def validate(arm):
    row, attempts = arm['row'], arm['attempts']
    if not math.isfinite(arm['seconds']) or arm['seconds'] <= 0. or not math.isfinite(row['score']):
        raise ValueError('Invalid elapsed time or score')
    if type(attempts) is not int or not 1 <= attempts <= 4 or 'cruise' not in row['cases']:
        raise ValueError('Incomplete centre history')
    tags = [r['tag'] for r in arm['conditions']]
    if tags[:attempts] != [f'center{i}' for i in range(attempts)]:
        raise ValueError('Unexpected centre sequence')
    probes = ('a_low','a_high','e_low','e_high')
    if tags[attempts:] != [k for k in probes if k in tags[attempts:]]:
        raise ValueError('Unexpected perturbation sequence')
    for record in row['cases'].values():
        if len(record['op'])!=3 or not all(math.isfinite(x) for x in record['op']):
            raise ValueError('Invalid operating point')


def snapshot(arm):
    # Make the single shareable report sufficient to diagnose any flagged condition.
    row = arm['row']
    result = {k: row[k] for k in ('eligible','score','power','flags','static_margin',
              'margin_bounds','slope_Nm_deg','slope_guard','extended_ok') if k in row}
    result.update(cells=arm['cells'], mass_g=arm['mass_g'], cg_mm=arm['cg_mm'],
                  neutral=arm['neutral'], passage=arm['passage'], conditions=[])
    for r in arm['conditions']:
        record = {k:r[k] for k in ('tag','op','steps','settled','total_seconds',
                  'fallback_seconds','fallback_reason','warm_used','mesh','extended_ok',
                  'peak_local','pressure_error_N','pressure_moment_error_Nm') if k in r}
        record['loads'] = {k:v for k,v in r['loads'].items() if k in
                           ('lift','drag','pitch','cm','residual','limits','balanced','guard')}
        if r.get('checks'):
            record['last_check'] = r['checks'][-1]
        result['conditions'].append(record)
    return result


def compare(a, b):
    validate(a)
    validate(b)
    left, right = a['row'], b['row']
    reasons, deltas = [], {}
    if left['id'] != right['id']:
        raise ValueError('Mismatched pair')
    if any(a[k] != b[k] for k in ('neutral', 'cells', 'mass_g', 'cg_mm')):
        reasons.append('different neutral geometry or mass')
    if left['eligible'] != right['eligible']:
        reasons.append('eligibility changed')
    if not left['eligible'] or not right['eligible']:
        reasons.append('untrimmed')
    if set(left['flags']) != set(right['flags']):
        reasons.append('screening flags changed')
    if any(set(v['row']['cases']) != {'cruise','a_low','a_high','e_low','e_high'}
           or len(v['conditions']) != v['attempts']+4 for v in (a,b)):
        reasons.append('incomplete perturbation panel')
    if (a['passage'] or {}).get('flow_status') != (b['passage'] or {}).get('flow_status'):
        reasons.append('duct flow changed direction')
    for name in sorted(left['cases'].keys() & right['cases'].keys()):
        x, y = left['cases'][name], right['cases'][name]
        d = dict(zip(('alpha_deg','elevator_deg','thrust_per_disk_N'),
                     [v-u for u,v in zip(x['op'],y['op'])]))
        d.update({k: y[f]-x[f] for k,f in FIELDS.items()})
        if name == 'cruise':
            d.update(power_W=right['power']-left['power'], score_points=right['score']-left['score'])
        deltas[name] = d
        reasons += [name+' '+k for k,v in d.items() if not math.isfinite(v) or abs(v)>LIMITS[k]]
    t = {k:timing(v) for k,v in [('reference',a),('trial',b)]}
    matched = not reasons
    for label, arm in (('reference',a),('trial',b)):
        # Superseded trim attempts are included in the timing, not the final decision.
        if any(not r['settled'] for r in arm['conditions'][arm['attempts']-1:]):
            reasons.append(label+' has unresolved final conditions')
    return dict(id=left['id'], status='HOLD' if reasons else 'PASS', reasons=reasons,
                within_comparison_limits=matched, delta_trial_minus_reference=deltas, timing=t,
                reference=snapshot(a), trial=snapshot(b),
                time_ratio=a['seconds']/b['seconds'], scores=[left['score'],right['score']],
                prediction=b['prediction'], flags=[left['flags'],right['flags']])


def report(done):
    if not done:
        raise ValueError('No pairs')
    comparisons = [compare(a,b) for a,b in done]
    if len({c['id'] for c in comparisons}) != len(done):
        raise ValueError('Duplicate candidate ID')
    ranking = {}
    for i, name in enumerate(('reference','trial')):
        rows = sorted((pair[i]['row'] for pair in done), key=score.order)
        ranking[name] = [r['id'] for r in rows]
    flips, near = [], []
    for x,y in combinations(comparisons, 2):
        d = [a-b for a,b in zip(x['scores'],y['scores'])]
        ids = [x['id'],y['id']]
        # If either gap is small, the ranking has limited resolution even if it agrees.
        if min(map(abs,d)) <= 2*LIMITS['score_points']:
            near.append(ids)
        if d[0]*d[1] < 0:
            flips.append(ids)
    same = ranking['reference'] == ranking['trial']
    total = [sum(pair[i]['seconds'] for pair in done) for i in (0,1)]
    ratio = total[0]/total[1]
    screen = same and all(p['status']=='PASS' for p in comparisons)
    qualified = screen and len(done) >= 2 and not near
    return dict(version='M5.22.6', counts=len(done), limits=LIMITS, comparisons=comparisons,
                ranks=ranking, rank_agrees=same if len(done)>1 else None, score_inversions=flips,
                near_ties=near, total_serial_s=total, raw_evaluations_per_hour=[3600*len(done)/x for x in total],
                raw_time_ratio=ratio, numerical_screen='PASS' if screen else 'HOLD',
                qualified_speedup=ratio if qualified else None,
                meets_2x=ratio>=2. if qualified else None,
                decision='HOLD' if not qualified else ('TARGET MET' if ratio>=2. else 'BELOW TARGET'))
