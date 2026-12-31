"""M5.22.4. Suggest a first powered cruise trim at 15 m/s.

Only a starting operating point. No fields, forces, eligibility or score are
transferred. The caller must solve and check balance as usual. The supplied
history contains derived descriptors from earlier CFD, with the entire test
panel omitted. Freeze history before beginning a new panel or generation.
"""
import json
from pathlib import Path

import numpy as np
from score517 import J, START

HERE = Path(__file__).resolve().parent
LOW = np.array([-2., -6., 2.7])
HIGH = np.array([2., 6., 5.3])
MAX_STEP = np.array([1.25, 2., .8])   # same limits as score517.advance
SPREAD = np.array([.40, .90, .25])    # reject conflicting neighbors
RADIUS = 1.2
MIN_SUPPORT = 2
K = 3

# Engineering scales per unit of Euclidean distance, fixed across panels.
# Units follow pop517. Allow small changes to the belly and appendages.
SCALES = dict(span=180., chord=40., taper=.12, inc=1.5, twist=1.2, sweep=3.,
              tailInc=1.2, tailChord=30., tailX=100., tailZ=40., elev=.10,
              station=120., pivotX=50., pivotZ=25., nacelle=.30, width=.10,
              height=.06, nose=.32, camX=425., cam=20., tiltCam=100., fins=8.,
              boom=100., wingZ=15., tip=100., dihedral=2., local=8.,
              after=.40, fin=100., rudder=40., finX=1200., toe=60.,
              finH=40., finL=150., finSweep=100., inW=65., inH=30.,
              boreW=85., boreH=25., outW=80., outH=30., outDX=200.)
SCALE = np.array(list(SCALES.values()))
MASS_SCALE = np.array([200., 10., 15.])  # g, CG x mm, CG z mm


def vector(items, n):
    a = np.asarray(items, dtype=float)
    if a.shape != (n,) or not np.isfinite(a).all():
        raise ValueError('Invalid trim vector')
    return a


def describe(candidate, mass=None):
    """Only input geometry and optional pre-CFD mass enter the target."""
    p = candidate['p']
    if (p['prop'], p['blades'], p['tilt']) != (12, 2, 0):
        raise ValueError('Outside powered cruise configuration')
    group = [p['foil'], p['arch'], p.get('podShape', 'legacy')]
    x = vector([p[k] for k in SCALES], len(SCALES))
    m = None
    if mass is not None:
        m = vector([mass['g'], mass['cg'][0], mass['cg'][2]], 3).tolist()
        if m[0] <= 0:
            raise ValueError('Invalid mass')
    return dict(id=candidate['id'], key=candidate.get('key'), group=group,
                x=x.tolist(), duct=p['duct'], m=m)


def observation(row):
    """Compress an eligible engine result row for use in a *future* panel.

    Caller supplies only completed FP64 15 m/s powered cruise results from
    compatible cases. A partial or off-trim CFD result is never a label.
    """
    if row.get('valid') is not True or row.get('eligible') is not True:
        raise ValueError('Need an eligible result')
    c = row['cases']['cruise']
    if c['balanced'] is not True or c['steps'] < 320 or c['window'] < 80:
        raise ValueError('Need a direct, guarded trim')
    guard = vector([c['guard'][k] for k in ('lift', 'drag', 'pitch')], 3)
    limits = vector(c['limits'], 3)
    error = abs(vector(c['residual'], 3)) + guard
    if (guard < 0).any() or (limits <= 0).any() or (error > limits).any():
        raise ValueError('Failed balance check')
    d = describe(row, dict(g=row['mass_g'], cg=row['cg_mm']))
    op = vector(c['op'], 3)
    if (op < LOW).any() or (op > HIGH).any():
        raise ValueError('Operating point out of bounds')
    return dict(**d, eligible=True, op=op.tolist(), guard_ratio=float(max(error / limits)))


def load_history():
    data = json.loads((HERE/'history.json').read_text())
    if data['features'] != list(SCALES) or data['speed_m_s'] != 15:
        raise ValueError('Incompatible trim history')
    return data['observations']


def neighbors(target, history, exclude):
    """Filter before reading labels. Withhold aliases and collapse repeats."""
    blocked = set(exclude) | {target['id']}
    for r in history:
        if r['id'] in blocked and r.get('key'):
            blocked.add(r['key'])
    if target.get('key'):
        blocked.add(target['key'])
    unique = {}
    for r in history:
        if (r['id'] in blocked or r.get('key') in blocked
                or r.get('eligible') is not True or r['group'] != target['group']):
            continue
        x = vector(r['x'], len(SCALES))
        dx = (target['x'] - x) / SCALE
        # Also exclude relabelled or nearly identical geometry if the key
        # is missing or changed under a different engine revision.
        if np.max(abs(dx)) < 1e-10 and r['duct'] == target['duct']:
            continue
        d2 = dx @ dx + .35**2 * (r['duct'] != target['duct'])
        m = vector(r['m'], 3)
        if target['m'] is not None:
            dm = (target['m'] - m) / MASS_SCALE
            d2 += dm @ dm
        op = vector(r['op'], 3)
        if (m[0] <= 0 or not 0 <= r['guard_ratio'] <= 1
                or (op < LOW).any() or (op > HIGH).any()):
            continue
        identity = (tuple(x), r['duct'])
        item = (float(np.sqrt(d2)), r['id'], tuple(op), tuple(m))
        # The same geometry cannot vote twice.
        unique[identity] = min(item, unique.get(identity, item))
    return sorted(unique.values())


def _estimate(target, history, exclude):
    pool = neighbors(target, history, exclude)
    chosen = [r for r in pool if r[0] <= RADIUS][:K]
    meta = dict(accepted=False, nearest=pool[0][0] if pool else None,
                neighbors=[r[1] for r in chosen], distances=[r[0] for r in chosen],
                support=len(chosen), radius=RADIUS, mass_corrected=False)

    def fallback(reason):
        return list(START), dict(**meta, reason=reason)

    if len(chosen) < MIN_SUPPORT:
        return fallback('insufficient nearby trim observations')
    points = np.array([r[2] for r in chosen])
    meta['spread'] = np.ptp(points, axis=0).tolist()
    if (np.asarray(meta['spread']) > SPREAD).any():
        return fallback('neighbor trims disagree')
    weights = 1. / (.10 + np.array(meta['distances']))**2
    weights /= weights.sum()
    guess = weights @ points
    if target['m'] is not None:
        # First-order correction for weight and longitudinal CG alone.
        # Moving CG aft by dx mm adds approximately W * dx / 1000 to My.
        # Use the existing G025 Jacobian and keep this correction small.
        grams, cx, _ = weights @ np.array([r[3] for r in chosen])
        dw = (target['m'][0] - grams) * .00980665
        moment = .00980665 * grams * (target['m'][1] - cx) * .001
        correction = np.linalg.solve(J, [dw, 0., -moment])
        if (abs(correction) > [.25, .5, .12]).any():
            return fallback('mass correction outside local range')
        guess += correction
        meta.update(mass_corrected=True, correction=correction.tolist())
    if (abs(guess - START) > MAX_STEP).any() or (guess < LOW).any() or (guess > HIGH).any():
        return fallback('outside initial trim trust region')
    meta.update(accepted=True, reason='nearby balanced observations', weights=weights.tolist())
    return guess.tolist(), meta


def propose(candidate, mass=None, history=None, exclude=()):
    """Return ([alpha_deg, elevator_deg, thrust_N_per_disk], diagnostic).

    Pass frozen observation() records as history, or omit for the archived
    set. Pass all other test IDs in exclude. An empty history forces START.
    """
    try:
        target = describe(candidate, mass)
        records = load_history() if history is None else list(history)
        return _estimate(target, records, exclude)
    except (OSError, KeyError, ValueError, TypeError, IndexError, OverflowError) as exc:
        return list(START), dict(accepted=False, reason='unusable trim data: '+type(exc).__name__,
                                 nearest=None, neighbors=[], distances=[], support=0, radius=RADIUS,
                                 mass_corrected=False)


def leave_one_out():
    """Interpolation diagnostic only. No matching shape or label enters its fit."""
    history = load_history()
    old, new = [], []
    for row in history:
        op, info = _estimate(row, history, ())
        if info['accepted']:
            old.append(abs(np.subtract(START, row['op'])))
            new.append(abs(np.subtract(op, row['op'])))
    return dict(total=len(history), accepted=len(new),
                accepted_mae_start=np.mean(old, axis=0).tolist() if new else None,
                accepted_mae_prediction=np.mean(new, axis=0).tolist() if new else None)


if __name__ == '__main__':
    print(json.dumps(leave_one_out(), indent=2))
