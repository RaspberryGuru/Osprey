"""Small v1912 FP64 integration tests and an isolated powered duct fixture."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import flow
import native520
import solver517 as foam


def duct(rt, root, alpha=2., delta=1., T=4.25):
    """Build a fresh 288-cell powered fixture. Delta and T are guard labels."""
    root = Path(root).resolve()
    root.mkdir(exist_ok=True, parents=True)
    case = root/'case'
    shutil.copytree(foam.HERE/'base', case)
    (root/'mass.json').write_text('{"cg":[50,0,0]}')
    (root/'op.json').write_text(json.dumps(dict(alpha=alpha, delta=delta, T=T)))
    (case/'system/blockMeshDict').write_text(foam._dictionary('blockMeshDict', """
scale 1;
vertices ((0 0 0)(1 0 0)(1 0.5 0)(0 0.5 0)(0 0 0.5)(1 0 0.5)(1 0.5 0.5)(0 0.5 0.5));
blocks (hex (0 1 2 3 4 5 6 7) (8 6 6) simpleGrading (1 1 1)); edges ();
boundary (
far {type patch; faces ((0 4 7 3)(4 5 6 7)(3 7 6 2));}
outlet {type patch; faces ((1 2 6 5));}
mid {type symmetry; faces ((0 1 5 4));}
body {type wall; faces ((0 3 2 1));}
);
"""))
    with (root/'block.log').open('wb') as log:
        subprocess.run(['blockMesh'], cwd=case, env=rt.foam_env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    acceleration = np.zeros((8*6*6, 3))
    acceleration[np.arange(len(acceleration)) % 8 == 3, 0] = 4.
    return rt.install_source(case, acceleration), [4.*.25/8, 0., 0.]


class Windows(unittest.TestCase):
    @staticmethod
    def trace(n=200):
        a = np.zeros((n,7))
        a[:,0] = np.arange(1, n+1)
        a[:,1:3] = (40., 7.)
        return a

    def test_windows(self):
        self.assertFalse(flow.convergence(self.trace(159), np.zeros(159))['settled'])
        a = self.trace()
        local = np.zeros(200)
        a[:40,1] += 10
        self.assertTrue(flow.convergence(a, local)['settled'])
        local[-160] = 1.01e-3
        self.assertFalse(flow.convergence(a, local)['settled'])
        local[-160] = 0
        for axis in (1,2,5):
            for start in (40,120):
                t = a.copy()
                t[start:start+20,axis] += .1
                t[start+20:start+40,axis] -= .1
                self.assertFalse(flow.convergence(t, local)['settled'])
            t = a.copy()
            t[-80:,axis] += .1
            self.assertFalse(flow.convergence(t, local)['settled'])

    def test_invalid(self):
        a = self.trace()
        with self.assertRaises(ValueError):
            flow.convergence(a, [0])
        for value in (np.nan, np.inf):
            a[-1,5] = value
            with self.assertRaises(foam.SolveReject):
                flow.convergence(a, np.zeros(len(a)))
        a[-1,5] = 0
        a[-1,0] = 198
        with self.assertRaises(foam.SolveReject):
            flow.convergence(a, np.zeros(len(a)))


@unittest.skipUnless(os.environ.get('OSPREY_SOLVER') or shutil.which('ospreySimpleFoam'),
                     'Set OSPREY_SOLVER for the native v1912 integration tests')
class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name)
        cls.rt = native520.Runtime(cls.base/'runtime')
        cls.centre = cls.base/'centre'
        duct(cls.rt, cls.centre)
        cls.reference = flow.solve(cls.rt, cls.centre, capture=True)

    def fixture(self, **op):
        root = Path(tempfile.mkdtemp(dir=self.base))
        return root, duct(self.rt, root, **op)

    def run_case(self, case, **opts):
        root, audit = case
        result = flow.solve(self.rt, root, **opts)
        self.rt.check_log((root/'solve.log').read_text(), *audit)
        self.assertEqual(len(result['trace']), result['steps'])
        self.assertEqual(result['flow']['total_seconds'], result['solver_seconds'])
        self.assertLess(result['final_force_max_error_N'], 2e-5)
        self.assertLess(result['final_moment_max_error_Nm'], 2e-5)
        return result

    def test_fixed_capture_and_continuation(self):
        self.assertTrue((self.centre/'case/160/U').is_file())
        self.assertTrue((self.centre/'case/320/p').is_file())
        self.assertIn('writeInterval 160;', (self.centre/'case/system/controlDict').read_text())
        self.assertEqual(self.reference['steps'],320)
        cold = self.run_case(self.fixture())
        np.testing.assert_allclose(cold['trace'], self.reference['trace'], atol=1e-9)
        fixed = self.fixture()
        # Prevent stopping to exercise every real continuation and trace merge.
        with patch.object(flow, 'LIMITS', np.full(3, -1.)):
            blocks = self.run_case(fixed, adaptive=True)
        self.assertEqual([x['steps'] for x in blocks['flow']['checks']], [200,240,280,320])
        self.assertFalse(blocks['flow']['settled'])
        self.assertIsNone(blocks['flow']['fallback_reason'])
        np.testing.assert_allclose(blocks['trace'][-1], cold['trace'][-1], atol=1e-8)

    def test_warm_aoa(self):
        case = self.fixture(alpha=2.75)
        result = self.run_case(case, source=self.centre, adaptive=True)
        self.assertTrue(result['flow']['warm_used'], result['flow'])
        self.assertTrue(result['flow']['settled'])
        self.assertEqual(result['steps'],200)
        self.assertFalse((case[0]/'case/0/phi').exists())
        u0 = (case[0]/'case/0/U').read_bytes()
        self.assertIn(b'internalField nonuniform', u0)
        self.assertIn(' '.join(f'{v:.16g}' for v in result['velocity']).encode(), u0)
        cold = self.run_case(self.fixture(alpha=2.75))
        # Confirm a changed trajectory and a matching late load estimate.
        self.assertGreater(abs(result['trace'][0][1]-cold['trace'][0][1]), .01)
        warm_mean = np.mean(result['trace'][-80:], axis=0)
        cold_mean = np.mean(cold['trace'][-80:], axis=0)
        # Means at 200 vs 320 have different residual drift. Require agreement
        # to a tenth of a part per million above a small floor for near-zero loads.
        np.testing.assert_allclose(warm_mean[1:],cold_mean[1:],atol=1e-9,rtol=1e-7)

    def test_warm_recovery(self):
        fixture = self.fixture(alpha=1.25)
        with patch.object(flow,'LIMITS',np.full(3,-1.)):
            got = self.run_case(fixture, steps=200, adaptive=True, source=self.centre)
        meta = got['flow']
        self.assertFalse(meta['warm_used'])
        self.assertTrue(meta['warm_requested'])
        self.assertIn('did not settle', meta['fallback_reason'])
        self.assertEqual(meta['rejected_checks'][0]['steps'], 200)
        self.assertGreater(meta['fallback_seconds'], 0.)
        self.assertLess(meta['fallback_seconds'], meta['total_seconds'])
        cold = self.run_case(self.fixture(alpha=1.25), steps=200)
        np.testing.assert_allclose(got['trace'], cold['trace'], atol=1e-10)

    def test_source_guard(self):
        for op in [dict(alpha=2.),dict(alpha=3.),dict(alpha=2.5,delta=1.5),
                   dict(alpha=2.5,T=4.5)]:
            with self.subTest(op=op):
                trial = self.run_case(self.fixture(**op), steps=3, source=self.centre)
                self.assertTrue(trial['flow']['fallback_reason'])
                self.assertFalse(trial['flow']['warm_used'])
        for path in ['case/constant/polyMesh/points','case/constant/diskAcceleration',
                     'case/0/U', 'case/320/k']:
            with self.subTest(path=path):
                copy = self.base/('wrong-'+Path(path).name)
                shutil.copytree(self.centre, copy)
                with (copy/path).open('ab') as out:
                    out.write(b'\n')
                trial = self.run_case(self.fixture(alpha=2.5), steps=3, source=copy)
                self.assertIn('changed',trial['flow']['fallback_reason'])

    def test_capture_guard(self):
        root, _ = self.fixture()
        for opts in (dict(steps=3),dict(adaptive=True),dict(source=self.centre)):
            with self.assertRaises(ValueError):
                flow.solve(self.rt, root, capture=True, **opts)
        with patch.object(flow,'_launch',side_effect=foam.SolveReject('injected failure')):
            with self.assertRaises(foam.SolveReject):
                flow.solve(self.rt, root, steps=8, capture=True)


if __name__ == '__main__':
    unittest.main()
