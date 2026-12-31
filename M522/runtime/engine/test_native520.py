"""Actual small FP64 OpenFOAM solve, field, disk and force checks, no downloads.
With an optional path to unpacked M5.18.3 evidence, replay G025's first three
iterations as well. The optional path must contain reference/ and ten/ cases.
"""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import numpy as np
import native520
import solver517 as fields


def require_rejected(method, *args):
    try:
        method(*args)
    except (ValueError, RuntimeError, InterruptedError):
        return
    raise AssertionError('An invalid test case was allowed')


def probe(rt, job):
    # The 1 x 0.5 x 0.5 m block has 32 x 20 x 20 equal-volume cells.
    spec = fields._probe_case(job, rt.foam_env)
    acceleration = np.zeros((spec['cells'], 3))
    acceleration[np.arange(len(acceleration)) % 32 == 12, 0] = 16.
    source = rt.install_source(job / 'case', acceleration)
    expected = np.array([16 * .25 / 32, 0., 0.])
    steps = []
    result = rt.solve(job, 'trim', 3, steps.append)
    text = (job / 'solve.log').read_text()
    actual = rt.check_log(text, source, expected)
    assert result['backend'] == 'cpu' and result['fp64'] and steps[-1] == 3
    assert np.asarray(result['trace']).shape == (3, 7)
    assert result['final_force_max_error_N'] < 2e-5 and result['final_moment_max_error_Nm'] < 2e-5
    require_rejected(rt.check_log, text, source, -expected)
    require_rejected(rt.check_log, text + text, source, expected)
    require_rejected(rt.solve, job, 'trim', 3)  # stale output
    print(f"CPU FP64 powered duct passed on {result['cells']} cells. Integral {actual}. "
          f"Pressure cross-check {result['final_force_max_error_N']:.3g} N.")


def replay(rt, job, old):
    import powered
    from pop517 import BASE
    base = old / 'reference'
    prior = old / 'ten'
    spec = json.loads((prior / 'spec.json').read_text())
    shutil.copytree(fields.HERE / 'base', job / 'case')
    (job / 'case/constant/polyMesh').symlink_to(base / 'case/constant/polyMesh', target_is_directory=True)
    shutil.copyfile(base / 'mass.json', job / 'mass.json')
    (job / 'op.json').write_text('{"alpha":2}')
    drive = powered.install(job, base, BASE, spec['source']['T'], install_source=rt.install_source)
    result = rt.solve(job, 'trim', 3)
    rt.check_log((job / 'solve.log').read_text(), drive['source'], drive['expected'])
    for name in ('force', 'moment'):
        path = f'case/postProcessing/loads/0/{name}.dat'
        before = fields._loadrecord(prior / path, spec)[:3]
        after = fields._loadrecord(job / path, result)
        np.testing.assert_allclose(after, before, atol=1e-8, rtol=1e-6)
        print(f"G025 {name} maximum absolute error {np.max(np.abs(before - after)):.4g} over 3 iterations.")


def test_native():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        rt = native520.Runtime(root)
        probe(rt, root / 'duct')
        rt.cancel()
        require_rejected(rt.solve, root / 'unused', 'trim', 2)


if __name__ == '__main__':
    test_native()
    if len(sys.argv) > 1:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            replay(native520.Runtime(root), root / 'G025', Path(sys.argv[1]).resolve())
