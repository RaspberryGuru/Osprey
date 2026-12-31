"""M5.22.2–3. Isolated OpenFOAM continuations and fixed-geometry AoA starts.

The unmodified native runtime supplies the cold reference. In experimental
runs each checkpoint is a clean solver exit with exact field and history
checks. No scratch from a rejected attempt is shared with the cold retry.
"""
from pathlib import Path
import json
import math
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time

import numpy as np
import solver517 as foam

NAMES = ('U', 'p', 'k', 'omega', 'nut')
INPUTS = ('constant/diskAcceleration', 'constant/transportProperties',
          'constant/turbulenceProperties', 'system/fvSchemes', 'system/fvSolution')
MESH = ('points', 'faces', 'owner', 'neighbour', 'boundary')
LIMITS = np.array([.05, .01, .002])   # L, D, My in N, N, Nm
LOCAL_LIMIT = 1e-3


def convergence(trace, local):
    """Two 80-record windows. Each gets four non-overlapping 20-record blocks."""
    a = np.asarray(trace, dtype=float)
    local = np.asarray(local, dtype=float)
    if a.shape != (len(a), 7) or local.shape != (len(a),):
        raise ValueError('Inconsistent force and continuity records')
    if not (np.isfinite(a).all() and np.isfinite(local).all() and
            np.array_equal(a[:, 0], np.arange(1, len(a)+1))):
        raise foam.SolveReject('Nonfinite or non-contiguous convergence records')
    if len(a) < 160:
        return dict(steps=len(a), settled=False, reason='Need two full 80-step windows')
    y = a[-160:, [1, 2, 5]].reshape(2, 4, 20, 3)
    drift = abs(np.diff(y.mean(axis=(1, 2)), axis=0)[0])
    spreads = np.ptp(y.mean(axis=2), axis=1)
    peak = float(np.max(abs(local[-160:])))
    settled = bool((drift <= LIMITS).all() and (spreads <= LIMITS).all() and peak <= LOCAL_LIMIT)
    return dict(steps=len(a), settled=settled, window=80, block=20,
                drift_L_D_My=drift.tolist(), spreads_L_D_My=spreads.tolist(),
                limits=LIMITS.tolist(), local_peak=peak, local_limit=LOCAL_LIMIT)


def _check(result, text):
    local = np.array(re.findall(r'sum local = ([^,]+)', text), dtype=float)
    return convergence(result['trace'], local)


def _signature(root, runtime):
    case = root/'case'
    inputs = INPUTS + tuple('constant/polyMesh/'+s for s in MESH)
    return dict(files={s: foam._hash(case/s) for s in inputs},
                binary=foam._hash(Path(runtime.binary)), mass=foam._hash(root/'mass.json'))


def _op(root):
    obj = json.loads((root/'op.json').read_text())
    values = {k: float(obj[k]) for k in ('alpha', 'delta', 'T')}
    if not all(math.isfinite(x) for x in values.values()):
        raise ValueError('Nonfinite operating point')
    return values


def _manifest(root, runtime, step):
    case = root/'case'
    return dict(op=_op(root), step=step, signature=_signature(root, runtime),
                initial={s: foam._hash(case/'0'/s) for s in NAMES},
                fields={s: foam._hash(case/str(step)/s) for s in NAMES + ('phi',)})


def _seed(runtime, root, source, staged, count):
    """Use only previous internal volume fields. New inlet and patch definitions
    come from the target. OpenFOAM reconstructs phi from U when 0/phi is absent.
    """
    src = Path(source).resolve()
    saved = json.loads((src/'flow-source.json').read_text())
    step = saved['step']
    if type(step) is not int or step <= 0 or _manifest(src, runtime, step) != saved:
        raise ValueError('Centre fields, operating point or inputs changed after validation')
    a, b = saved['op'], _op(root)
    if b['T'] != a['T'] or b['delta'] != a['delta']:
        raise ValueError('Elevator or thrust mismatch')
    if not 0 < abs(b['alpha']-a['alpha']) <= .750000001:
        raise ValueError('Requires a distinct same-centre AoA within 0.75 degrees')
    if saved['signature'] != _signature(root, runtime):
        raise ValueError('Mesh, source, solver settings or mass mismatch')
    for name in NAMES:
        field = src/'case'/str(step)/name
        width = 3 if name == 'U' else 1
        arr = foam._array(field, '<f8', width, field=True)[0]
        if len(arr) != count or not np.isfinite(arr).all():
            raise ValueError('Bad source field '+name)
        dst = staged/'case'/'0'/name
        text = dst.read_text()
        head, boundary = text.split('boundaryField', 1)
        head = head.replace('format ascii;', 'format binary; arch "LSB;label=32;scalar=64";')
        header = head.split('internalField', 1)[0]
        kind = 'vector' if width == 3 else 'scalar'
        with dst.open('wb') as f:
            f.write((header+f'internalField nonuniform List<{kind}>\n{count}\n(').encode())
            f.write(memoryview(arr).cast('B'))
            f.write((')\n;\nboundaryField'+boundary).encode())
    if (staged/'case/0/phi').exists():
        raise ValueError('Stale flux in target')


def _launch(rt, work, progress):
    """Mirror native cancellation, field precision and turbulence checks."""
    if rt._cancel.is_set():
        raise InterruptedError('Campaign cancelled')
    logfile = work/'block.log'
    with logfile.open('wb') as out:
        proc = subprocess.Popen([rt.binary], cwd=work/'case', env=rt.foam_env, stdout=out,
                                stderr=subprocess.STDOUT, start_new_session=True)
        last = 0
        try:
            while proc.poll() is None:
                if rt._cancel.is_set():
                    raise InterruptedError('Campaign cancelled')
                try:
                    proc.wait(timeout=.6)
                except subprocess.TimeoutExpired:
                    if progress:
                        with logfile.open('rb') as fp:
                            fp.seek(max(0, logfile.stat().st_size-32768))
                            steps = re.findall(rb'^Time = (\d+)\s*$', fp.read(), re.M)
                        if steps and int(steps[-1]) > last:
                            last = int(steps[-1])
                            progress(last)
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()
                except ProcessLookupError:
                    pass
    text = logfile.read_text(errors='replace')
    if proc.returncode:
        raise foam.SolveReject(f'Solver exit {proc.returncode} · '+text[-600:])
    if (not re.search(r'^End\s*$', text, re.M) or 'LSB;label=32;scalar=64' not in text
            or 'OPENFOAM=1912' not in text or 'Selecting RAS turbulence model kOmegaSST' not in text):
        raise RuntimeError('Invalid solver trace or model')
    return text


def _merge(work, start, end, spec, text):
    """Retain unedited per-block logs, including the integral on every restart."""
    (work/f'block-{end}.log').write_text(text)
    integral = re.findall(r'^Disk acceleration integral \(m4/s2\) = \(([^)]+)\)', text, re.M)
    if len(integral) != 1:
        raise RuntimeError('No unique disk integral')
    if not start:
        return text
    full = (work/'solve.log').read_text()
    if 'Disk acceleration integral (m4/s2) = ('+integral[0]+')' not in full:
        raise RuntimeError('Inconsistent disk integral across continuation')
    base = work/'case/postProcessing/loads'
    for name in ('force.dat', 'moment.dat'):
        raw = (base/str(start)/name).read_text()
        center = re.search(r'#\s*CofR\s*:\s*\(([^)]+)\)', raw)
        if not center or not np.allclose(np.fromstring(center[1], sep=' '), spec['cg_m'],
                                         atol=1e-10, rtol=0):
            raise RuntimeError('CofR changed on continuation')
        with (base/'0'/name).open('a') as out:
            out.write(raw)
    return full+text.replace('Disk acceleration integral (m4/s2)', 'Restart disk acceleration integral (m4/s2)')


def _run(rt, root, work, steps, source, adaptive, progress, checks, capture):
    spec = foam._prepare(root, 'trim', steps)
    case = work/'case'
    case.mkdir()
    (case/'constant').symlink_to(root/'case/constant', target_is_directory=True)
    for s in ('system', '0'):
        shutil.copytree(root/'case'/s, case/s)
    src = foam._array(case/'constant/diskAcceleration', '<f8', 3, field=True)[0]
    if len(src) != spec['cells'] or not np.isfinite(src).all():
        raise ValueError('Bad disk field')
    del src
    if source is not None:
        _seed(rt, root, source, work, spec['cells'])
    settings = case/'system/controlDict'
    template = settings.read_text()
    start = 0
    ends = list(range(200, steps, 40)) if adaptive else []
    for end in ends + [steps]:
        interval = end//2 if capture else end
        settings.write_text(template.replace('startTime 0;', f'startTime {start};')
                            .replace(f'endTime {steps};', f'endTime {end};')
                            .replace(f'writeInterval {steps};', f'writeInterval {interval};'))
        text = _launch(rt, work, progress)
        text = _merge(work, start, end, spec, text)
        (work/'solve.log').write_text(text)
        result = foam._diagnostics(work, dict(spec, steps=end), text)
        check = _check(result, text)
        checks.append(check)
        if progress:
            progress(end)
        if check['settled']:
            break
        start = end
    if source is not None and steps >= 160 and not check['settled']:
        raise foam.SolveReject('Warm run did not settle within cap')
    # Publish only after the final pressure re-integration has passed.
    outputs = ['postProcessing', str(end)]
    if capture:
        mid = end//2
        for name in NAMES + ('phi',):
            field = foam._array(case/str(mid)/name, '<f8', 3 if name == 'U' else 1, field=True)[0]
            if (name != 'phi' and len(field) != spec['cells']) or not np.isfinite(field).all():
                raise foam.SolveReject('Invalid captured field '+name)
        outputs.append(str(mid))
    for name in outputs:
        (case/name).rename(root/'case'/name)
    if source is not None:
        for name in NAMES:
            (case/'0'/name).replace(root/'case/0'/name)
    if capture:
        settings.replace(root/'case/system/controlDict')
    for log in work.glob('*.log'):
        if log.name != 'block.log':
            log.rename(root/log.name)
    result['backend'] = 'cpu'
    return result


def solve(runtime, root, steps=320, source=None, adaptive=False, progress=None, capture=False):
    """Return the native diagnostics plus flow metadata. All elapsed seconds
    include checks. A failed warm or experimental pass receives one fresh,
    full-length cold reference solve, including its original diagnostics.
    """
    root = Path(root).resolve()
    started = time.monotonic()
    if type(steps) is not int or steps <= 0:
        raise ValueError('Expected a positive integer cap')
    if capture and (source is not None or adaptive or steps % 2):
        raise ValueError('Capture needs a fixed even cold run')
    if (root/'case/0/phi').exists():
        raise ValueError('Fresh case must not contain an existing 0/phi')
    meta = dict(warm_requested=source is not None, warm_used=False,
                fallback_reason=None, fallback_seconds=0., adaptive=bool(adaptive),
                cap=steps, capture=bool(capture), checks=[], rejected_checks=[])
    result = None
    if source is not None or adaptive or capture:
        with tempfile.TemporaryDirectory(dir=root, prefix='trial-') as name:
            work = Path(name)
            try:
                result = _run(runtime, root, work, steps, source, adaptive, progress, meta['checks'], capture)
                meta['warm_used'] = source is not None
            except InterruptedError:
                raise
            except (ValueError, RuntimeError, OSError, KeyError, TypeError) as exc:
                if capture:
                    raise
                meta['fallback_reason'] = type(exc).__name__+' · '+str(exc)[-600:]
                meta['rejected_checks'] = meta['checks']
                meta['checks'] = []
                meta['fallback_seconds'] = time.monotonic()-started
                if (work/'block.log').exists():
                    shutil.copyfile(work/'block.log', root/'rejected-block.log')
    if result is None:
        result = runtime.solve(root, 'trim', steps, progress)
        meta['checks'].append(_check(result, (root/'solve.log').read_text()))
    meta['settled'] = meta['checks'][-1]['settled']
    if source is None and (root/'op.json').is_file():
        manifest = _manifest(root, runtime, result['steps'])
        (root/'flow-source.json').write_text(json.dumps(manifest, allow_nan=False))
    meta['total_seconds'] = time.monotonic()-started
    result['solver_seconds'] = meta['total_seconds']
    result['flow'] = meta
    return result
