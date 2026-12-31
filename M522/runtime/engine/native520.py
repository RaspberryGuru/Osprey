"""Serial CPU OpenFOAM v1912 / FP64 with prescribed body force, one process per case.

Use a pool of independent cases. Do not invoke MPI on the sparse disk ordering.
The OpenFOAM binary is compiled in the image from pinned upstream source.
"""
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import solver517 as fields


def install_source(case, accel):
    """Prescribe the disk acceleration in mesh order, in m/s², without dynamic code."""
    case = Path(case)
    path = case / 'constant' / 'diskAcceleration'
    if any(os.path.lexists(case / p) for p in ('constant/fvOptions', 'system/fvOptions', 'dynamicCode')):
        raise ValueError('A clean case without other sources is required')
    a = np.ascontiguousarray(accel, dtype='<f8')
    if a.ndim != 2 or a.shape[1] != 3 or len(a) >= 2**31 or not np.isfinite(a).all():
        raise ValueError('Expected a finite cell-by-component acceleration field')
    loaded = int(np.count_nonzero(np.any(a != 0, axis=1)))
    if not loaded:
        raise ValueError('The powered case requires a loaded disk')
    header = f"""FoamFile
{{
    version 2.0;
    format binary;
    arch "LSB;label=32;scalar=64";
    class volVectorField;
    location "constant";
    object diskAcceleration;
}}
dimensions [0 1 -2 0 0 0 0];
internalField nonuniform List<vector>
{len(a)}
("""
    end = b""")
;
boundaryField
{
    mid { type symmetry; }
    far { type zeroGradient; }
    outlet { type zeroGradient; }
    body { type zeroGradient; }
}
"""
    with path.open('xb') as handle:
        handle.write(header.encode('ascii'))
        handle.write(memoryview(a).cast('B'))
        handle.write(end)
    if not np.array_equal(fields._array(path, '<f8', 3, field=True)[0], a):
        raise IOError('Disk field round-trip failed')
    return dict(cells=len(a), loaded=loaded, sha256=fields._hash(path), source='diskAcceleration')


def check_log(txt, audit, expected):
    """Check the compiled solver's actual integrated force per density (m⁴/s²)."""
    markers = re.findall(r'^Disk acceleration integral \(m4/s2\) = \(([^)]+)\)\s*$', txt, re.M)
    if len(markers) != 1 or audit.get('source') != 'diskAcceleration' or not 0 < audit['loaded'] <= audit['cells']:
        raise RuntimeError('Missing or invalid CPU actuator disk audit')
    measured = np.asarray(markers[0].split(), dtype=float)
    reference = np.asarray(expected, dtype=float)
    if (measured.shape != (3,) or reference.shape != (3,) or not np.isfinite(measured).all() or
            not np.allclose(measured, reference, atol=2e-7, rtol=2e-6)):
        raise RuntimeError(f'CPU disk integral {measured} disagrees with expected {reference}')
    return measured.tolist()


class Runtime:
    """One caller-controlled campaign-wide admission limit, up to six solver processes."""
    workers = 6
    install_source = staticmethod(install_source)
    check_log = staticmethod(check_log)

    def __init__(self, work):
        self.work = Path(work).resolve()
        self.work.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', LC_ALL='C')
        env.pop('PWD', None)
        env.setdefault('WM_PROJECT_DIR', '/usr/share/openfoam')
        env.setdefault('WM_PROJECT_VERSION', 'v1912')
        env.setdefault('FOAM_ETC', env['WM_PROJECT_DIR'] + '/etc')
        self.foam_env = env
        self.binary = shutil.which(env.get('OSPREY_SOLVER', 'ospreySimpleFoam'), path=env.get('PATH'))
        if sys.byteorder != 'little' or not self.binary:
            raise RuntimeError('Use the little-endian Linux container with the compiled ospreySimpleFoam')
        self.binary = str(Path(self.binary).resolve())
        for tool in (self.binary, 'blockMesh', 'snappyHexMesh', 'mirrorMesh', 'refineHexMesh', 'surfaceCheck',
                     'surfaceConvert', 'checkMesh', 'postProcess'):
            test = subprocess.run([tool, '-help'], env=env, text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT)
            if test.returncode or '1912' not in test.stdout or 'LSB;label=32;scalar=64' not in test.stdout:
                raise RuntimeError(f'OpenFOAM v1912 FP64 preflight failed for {tool}: {test.stdout[-400:]}')
        if not shutil.which('ospreySurfaceCheck', path=env.get('PATH')):
            raise RuntimeError('Missing CGAL verifier. Build the updated M5.20.1 Docker image.')
        self.info = dict(backend='cpu', arch=platform.machine(), precision='FP64', foam='v1912',
                         solver='ospreySimpleFoam', solver_sha256=fields._hash(self.binary),
                         pressure_relTol=0.01, source='diskAcceleration')
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def solve(self, root, condition, steps, progress=None):
        """Run a symmetric powered cruise case and return the full-span dimensional load history."""
        if self._cancel.is_set():
            raise InterruptedError('Campaign cancelled')
        if condition != 'trim':
            raise ValueError('Native campaign supports the powered trim panel only')
        start = time.monotonic()
        root = Path(root).resolve()
        case = root / 'case'
        spec = fields._prepare(root, condition, steps)
        source = fields._array(case / 'constant/diskAcceleration', '<f8', 3, field=True)[0]
        if len(source) != spec['cells']:
            raise ValueError('Disk field belongs to a different mesh')
        del source
        log = root / 'solve.log'
        last = 0
        with log.open('wb') as output:
            proc = subprocess.Popen([self.binary], cwd=case, env=self.foam_env, stdout=output,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            try:
                while proc.poll() is None:
                    if self._cancel.is_set():
                        raise InterruptedError('Campaign cancelled')
                    try:
                        proc.wait(timeout=.6)
                    except subprocess.TimeoutExpired:
                        if progress:
                            with log.open('rb') as reader:
                                reader.seek(max(0, log.stat().st_size - 32768))
                                current = re.findall(rb'^Time = (\d+)\s*$', reader.read(), re.M)
                            if current and int(current[-1]) > last:
                                last = int(current[-1])
                                progress(last)
            finally:
                if proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
        text = log.read_text(errors='replace')
        if proc.returncode:
            err = f'CPU solver exited {proc.returncode}\n{text[-1750:]}'
            if proc.returncode == -signal.SIGFPE or 'Floating point exception' in text[-1800:]:
                raise fields.SolveReject(err)
            raise RuntimeError(err)
        if (not re.search(r'^End\s*$', text, re.M) or 'LSB;label=32;scalar=64' not in text or
                'OPENFOAM=1912' not in text or 'Selecting RAS turbulence model kOmegaSST' not in text):
            raise RuntimeError('Incomplete CPU solver trace or wrong solver model')
        result = fields._diagnostics(root, spec, text)
        result.update(backend='cpu', solver_seconds=round(time.monotonic() - start, 3))
        if progress and last < steps:
            progress(steps)
        return result
