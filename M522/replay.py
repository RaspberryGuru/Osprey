"""Check fixed operating points from earlier FP64 M5.18.7/M5.19 generation ZIPs.

From the project root, with NumPy installed
    PYTHONPATH=engine python3 M522/replay.py path/to/gen-004.zip path/to/gen-005.zip

This reads archived force traces without extracting files. The two arms are
the same solve and its prefix. There are no runs, trim predictions, timing
claims or changes to the model, training records, panel or acceptance limits.
"""
from argparse import ArgumentParser
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

import flow
import metrics
import score517 as score
import store517


TAGS = ('cruise', 'a_low', 'a_high', 'e_low', 'e_high')
CHECKS = (200, 240, 280, 320)


def read(z, name):
    data = z.read(name)
    if name.endswith('.gz'):
        data = gzip.decompress(data)
    obj = json.loads(data)
    if 'payload' not in obj:
        return obj
    if store517.key(obj['payload']) != obj['sha256']:
        raise ValueError('Checkpoint checksum mismatch in '+name)
    return obj['payload']


def verify_prefix(trace, n, bound):
    """Independent check of summary indexing and convergence at this step."""
    actual = metrics.summarize(trace[:n], n)
    # Force score517 to use its production 80-record windows. The untouched
    # earlier samples never enter the two windows under comparison.
    aligned = trace.copy()
    aligned[-n:, 1:] = trace[:n, 1:]
    if score.summarize(aligned, 320) != dict(actual, steps=320):
        raise ValueError('Window mismatch at step '+str(n))
    slab = trace[n-160:n][:, [1, 2, 5]]
    old, late = slab[:80], slab[80:]
    ok = (abs(late.mean(0)-old.mean(0)) <= flow.LIMITS).all()
    for window in (old, late):
        means = [window[i:i+20].mean(0) for i in range(0, 80, 20)]
        ok = ok and (np.ptp(means, axis=0) <= flow.LIMITS).all()
    check = flow.convergence(trace[:n], np.full(n, bound))
    if check['settled'] != bool(ok):
        raise ValueError('Convergence mismatch at step '+str(n))
    return actual, check['settled']


def condition(info, mass, z):
    solver = info['solver']
    trace = np.asarray(solver['trace'], dtype=float)
    if (solver['backend'] != 'cuda' or solver['fp64'] is not True
            or solver['steps'] != 320 or trace.shape != (320, 7)
            or abs(np.linalg.norm(solver['velocity']) - 15.) > 1.e-9):
        raise ValueError('Expected a 320-step FP64 Vela cruise case at 15 m/s')
    # These archives store the full-run peak, not a continuity time series.
    # A peak below the limit is sufficient for every prefix. A larger peak
    # cannot identify a failed window and this audit then has no verdict.
    bound = solver['peak_local']
    if not 0. <= bound <= flow.LOCAL_LIMIT:
        raise ValueError('Cannot certify continuity from the archived peak')
    outcomes = {}
    for steps in CHECKS:
        stats, settled = verify_prefix(trace, steps, bound)
        loads = score.balance(stats, info['op'], mass, z)
        outcomes[steps] = dict(steps=steps, settled=settled, loads=loads)
    full = outcomes[320]
    for k in ('lift', 'drag', 'pitch', 'cm', 'op', 'residual', 'limits'):
        np.testing.assert_allclose(full['loads'][k], info['loads'][k], rtol=0., atol=1.e-12)
    first = next((v for v in outcomes.values() if v['settled']), full)
    return full, first


def replay_pair(z, root, row):
    mass = read(z, root+'mass.json')
    arms = [[], []]
    neutral = None
    for tag in TAGS:
        info = read(z, root+tag+'.json.gz')
        if info['loads'] != row['cases'][tag]:
            raise ValueError('Case differs from archived row')
        if neutral is None:
            neutral = info['mesh']['neutral_hash']
        if neutral != info['mesh']['neutral_hash']:
            raise ValueError('Neutral geometry changed')
        ref, trial = condition(info, mass, .001*row['p']['pivotZ'])
        # Shared archived times only satisfy the report interface. No
        # independent timings exist for prefixes and none are exported.
        duration = info['solver']['solver_seconds']
        for records, case in zip(arms, (ref, trial)):
            records.append(dict(**case, tag='center0' if tag == 'cruise' else tag,
                                op=info['op'], elapsed_s=duration, total_seconds=duration,
                                fallback_reason=None, fallback_seconds=0., warm_used=False))
    pair = []
    for conditions in arms:
        tests = {k: c['loads'] for k, c in zip(TAGS, conditions)}
        new = score.rank(dict(id=row['id'], key=row['key']), tests, mass, row['layout'],
                         row['power'], row['extended_ok'])
        if row['passage'] and row['passage']['mass_g_s'] < 0:
            new['flags'].append('reverse duct flow')
        pair.append(dict(row=new, conditions=conditions, attempts=1, neutral=neutral,
                         cells=row['cells'], mass_g=mass['g'], cg_mm=mass['cg'],
                         passage=row['passage'], prediction={}, grid_s=0., gallery_s=0.,
                         seconds=sum(r['elapsed_s'] for r in conditions)))
    rebuilt = pair[0]['row']
    if (rebuilt['eligible'] != row['eligible'] or abs(rebuilt['score']-row['score']) > 1.e-10
            or set(rebuilt['flags']) != set(row['flags'])):
        raise ValueError('Archived score or eligibility mismatch for '+row['id'])
    return pair


def audit(paths):
    sources, pairs = [], []
    for path in paths:
        with open(path, 'rb') as file:
            digest = hashlib.file_digest(file, 'sha256').hexdigest()
        count = 0
        with ZipFile(path) as z:
            for name in sorted(z.namelist()):
                if not name.endswith('/result.json'):
                    continue
                row = read(z, name)['row']
                if row.get('valid') is True and row.get('eligible') is True:
                    pairs.append(replay_pair(z, name[:-len('result.json')], row))
                    count += 1
        if not count:
            raise ValueError('No eligible aircraft in an input archive')
        sources.append(dict(sha256=digest, aircraft=count))
    report = metrics.report(pairs)
    comparisons = report['comparisons']
    full = [c for a, _ in pairs for c in a['conditions']]
    prefix = [c for _, b in pairs for c in b['conditions']]
    return dict(
        scope='Fixed-point Vela GPU trace prefixes vs their own 320-step results. No CPU speedup measured.',
        separation='Diagnostic replay includes panel cases. It never trains or runs the predictor. Its frozen history excludes panel cases.',
        assumptions='Five terminal conditions per previously balanced aircraft. Fixed operating points, power and geometry. Whole-run continuity peak bounds every prefix. Historical extended mesh warnings remain.',
        archives=sorted(sources, key=lambda a:a['sha256']),
        aircraft=len(pairs), terminal_cases=len(full), checks=list(CHECKS),
        verified_prefixes=len(full)*len(CHECKS), archived_scores_verified=len(pairs),
        prefix_steps=dict(Counter(r['steps'] for r in prefix)),
        settled_at_320=sum(c['settled'] for c in full),
        settled_at_first_pass_or_cap=sum(c['settled'] for c in prefix),
        within_comparison_limits=sum(r['within_comparison_limits'] for r in comparisons),
        passed_pairs=sum(r['status']=='PASS' for r in comparisons),
        reasons=dict(Counter(s for r in comparisons for s in r['reasons'])),
        rank_agrees=report['rank_agrees'], near_ties=len(report['near_ties']),
        rank_pair_count=len(pairs)*(len(pairs)-1)//2,
        score_inversions=len(report['score_inversions']), numerical_screen=report['numerical_screen'])


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archives', nargs='+', type=Path)
    print(json.dumps(audit(parser.parse_args().archives), indent=2, sort_keys=True, allow_nan=False))
