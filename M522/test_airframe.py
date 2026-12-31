"""Exercise both campaign drivers against the same analytic load fixture.

The synthetic loads, mesh identifiers and rendering are for control-flow tests
only. No external solver, volume mesh, CFD performance or aerodynamic evidence.
"""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import json
import math
import re
import shutil
import tempfile
import unittest

import numpy as np

import airframe as af
import flow
import metrics
import native520
import predict

MASS = dict(g=4140., cg=[83., -1.5, -95.], S=.5, mac=280.)
TARGET = np.array([1., .8, 4.435])


def fresh(runner, design, dest):
    base = runner.local/af.campaign.childname(design)
    base.mkdir(exist_ok=True)
    for name, data in [('mass', MASS), ('model', design), ('surface', {})]:
        af.campaign.save_json(base/(name+'.json'), data)
    af.campaign.save_json(dest/'mass.json', MASS)
    return base, dict(points_sha256='neutral', cells=1)


def trim(job, env, condition, baseline, degrees):
    # Small independent mesh directories. Actual M520 cache validation and
    # copy-on-restore, source hashes, field transfer and warm guards stay enabled.
    shutil.copytree(af.mesh.home/'base', job/'case')
    for name in ('mass.json', 'model.json', 'surface.json'):
        shutil.copyfile(baseline/name, job/name)
    mesh = job/'case/constant/polyMesh'
    mesh.mkdir()
    (mesh/'owner').write_text('nCells: 1')
    (mesh/'points').write_text(str(degrees))
    (mesh/'boundary').write_text('\n'.join(x+' { nFaces 1; }' for x in ('far','outlet','mid','body')))
    for name in ('faces','neighbour'):
        (mesh/name).write_text(name)
    return dict(cells=1, half=True, standard_ok=True, extended_ok=True,
                elevator_deg=degrees, points_sha256=af.cache.inventory(mesh)['points'])


def output(job, steps):
    """One Newton step from START. Undo the thrust terms applied in balance()."""
    op = af.powered.load(job/'op.json')
    a, e, t = op['alpha'], op['delta'], op['T']
    l, d, m = af.score.J @ (np.array([a,e,t])-TARGET)
    z = af.powered.hub(af.powered.load(job/'model.json')['p'])[2]
    l += MASS['g']*.00980665 - 2*t*math.sin(math.radians(a))
    d += 2*t*math.cos(math.radians(a))
    m += 2*t*(z-.001*MASS['cg'][2])
    trace = [[i,l,d,0.,0.,m,0.] for i in range(1,steps+1)]
    return dict(trace=trace, steps=steps, solver_seconds=0.)


def log(steps):
    return 'Disk acceleration integral (m4/s2) = (1 0 0)\n'+('sum local = 1e-9,\n'*steps)


def reference(job, condition, steps, progress):
    flow.foam._prepare(job, condition, steps)
    (job/'solve.log').write_text(log(steps))
    return output(job, steps)


class Panel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.design = json.loads((predict.HERE/'panel.json').read_text())[0]
        self.rt = SimpleNamespace(foam_env={}, info={}, workers=1, binary=__file__,
                                  install_source=native520.install_source,
                                  check_log=native520.check_log, solve=reference)
        self.lease = Mock()
        self.warm = []
        self.reject = None
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(af.campaign.Campaign, 'fresh', fresh))
        self.enterContext(patch.object(af.mesh, 'prepare', trim))
        self.enterContext(patch.object(af.powered, 'install', self.install))
        self.enterContext(patch.object(af.pictures517, 'render', self.render))
        self.capture = self.enterContext(patch.object(af.particle_capture, 'capture', return_value=b'{}'))
        self.measure = self.enterContext(patch.object(af.passage87, 'measure',
                                          return_value=dict(flow_status='ok',mass_g_s=1.)))
        self.enterContext(patch.object(af.make_proxy, 'profile', side_effect=ValueError))
        self.enterContext(patch.object(flow, '_launch', self.launch))
        self.enterContext(patch.object(flow.foam, '_diagnostics',
                          side_effect=lambda work,spec,text: output(work.parent,spec['steps'])))

    def install(self, job, base, params, thrust, install_source):
        if job.name.startswith('a_'):
            src = base/'private-trim/polyMesh'
            dst = job/'case/constant/polyMesh'
            self.assertEqual(af.cache.inventory(src), af.cache.inventory(dst))
            for name in flow.MESH:
                self.assertFalse((src/name).samefile(dst/name))
        source = install_source(job/'case', np.array([[thrust,0.,0.]]))
        return dict(source=source, expected=[1.,0.,0.], disk=dict(active=True),
                    motor=dict(total=25.*thrust))

    @staticmethod
    def render(case, steps, speed, dest, cid, params):
        dest.mkdir()
        for name in ('pressure.webp','wake.webp'):
            (dest/name).write_bytes(b'fixture')
        return {}

    def launch(self, rt, work, progress):
        # The real seed code must accept these volume fields and reconstruct
        # the target inlet, without importing the prior surface flux.
        case = work/'case'
        tag = work.parent.name
        if b'nonuniform' in (case/'0/U').read_bytes():
            self.warm.append(tag)
            self.assertFalse((case/'0/phi').exists())
            if self.reject == tag:
                raise flow.foam.SolveReject('injected warm rejection')
        steps = int(re.search(r'endTime (\d+);', (case/'system/controlDict').read_text())[1])
        end = case/str(steps)
        end.mkdir()
        (case/'postProcessing').mkdir()
        for name in flow.NAMES+('phi',):
            width = 3 if name == 'U' else 1
            kind = 'vector' if width==3 else 'scalar'
            header = f'format binary; arch "LSB;label=32;scalar=64"; internalField nonuniform List<{kind}>\n1\n('
            (end/name).write_bytes(header.encode()+np.ones(width,dtype='<f8').tobytes()+b')')
        return log(steps)

    def run_arm(self, label, trial):
        scratch = self.root/('scratch-'+label)
        scratch.mkdir()
        dest = self.root/label
        arm = af.evaluation(self.rt,scratch,dest,self.design,trial,(),self.lease)
        for row in arm['conditions']:
            case = af.campaign.read(dest/(row['tag']+'.json.gz'))
            self.assertEqual(case['loads']['window'], 80)
            self.assertEqual(case['loads']['steps'], row['steps'])
            self.assertEqual(case['mesh'].get('reused_center_mesh',False), row['tag'].startswith('a_'))
            self.assertEqual(case['flow']['warm_used'], row['warm_used'])
            self.assertGreaterEqual(row['elapsed_s'], row['prepare_s'] + row['total_seconds'])
        totals = metrics.timing(arm)
        self.assertGreaterEqual(arm['seconds'], totals['condition_s']+arm['gallery_s']+arm['grid_s'])
        return arm

    def test_both_arms_and_production(self):
        # Compare the reference against M520's own full trim and perturbation
        # loop, rather than a duplicate list of expected forces.
        runner = af.campaign.Campaign(self.root/'old', self.root/'work',
                                     dict(count=32,steps=320), 'fixture', self.rt)
        runner.local, runner.guard = runner.work, self.lease
        old = runner.evaluate(self.design, self.root/'old')
        ref = self.run_arm('ref', False)
        for field in ('cases','score','flags','eligible','power','static_margin'):
            self.assertEqual(old[field],ref['row'][field])
        self.assertEqual(ref['attempts'],2)
        self.assertFalse(self.warm)
        trial = self.run_arm('trial', True)
        self.assertTrue(trial['prediction']['accepted'])
        self.assertEqual(trial['attempts'],1)
        self.assertEqual(self.warm,['a_low','a_high'])
        self.assertEqual([r['tag'] for r in trial['conditions']],
                         ['center0','a_low','a_high','e_low','e_high'])
        self.assertEqual([c.args[2] for c in self.capture.call_args_list],[320,320,200])
        for capture in self.capture.call_args_list:
            self.assertEqual(capture.args[3]['disk_audit'], {'active': True})
        self.assertEqual([c.args[3] for c in self.measure.call_args_list],[320]*4+[200])
        self.assertEqual(metrics.timing(ref)['accepted_iterations'],6*320)
        self.assertEqual(metrics.timing(trial)['accepted_iterations'],5*200)
        self.assertEqual(metrics.compare(ref,trial)['status'],'PASS')
        # No speedup qualification on a single pair, even with perfect agreement.
        self.assertIsNone(metrics.report([(ref,trial)])['qualified_speedup'])
        trial['conditions'][-1]['settled'] = False
        self.assertEqual(metrics.compare(ref,trial)['status'],'HOLD')

    def test_g025_stays_unseeded(self):
        self.design['id'] = 'G025'
        with patch.object(predict, 'propose', side_effect=AssertionError('G025 used predictor')):
            trial = self.run_arm('anchor', True)
        self.assertEqual(trial['conditions'][0]['op'], af.score.START)
        self.assertFalse(trial['prediction']['accepted'])
        self.assertEqual(self.warm, ['a_low','a_high'])

    def test_rejected_warm_does_not_touch_second_probe(self):
        self.reject = 'a_low'
        trial = self.run_arm('retry', True)
        stats = metrics.timing(trial)
        self.assertEqual(self.warm,['a_low','a_high'])
        self.assertEqual((stats['cold_retries'],stats['warm']),(1,1))
        self.assertGreater(stats['rejected_s'],0.)
        self.assertLess(stats['rejected_s'],stats['solve_and_checks_s'])
        self.assertEqual([c['steps'] for c in trial['conditions']],[200,320,200,200,200])

    def test_missing_elevator_is_not_accepted(self):
        self.assertEqual(len(af.panel([1.,5.5,4.])),4)
        self.assertEqual(len(af.panel([1.,-5.51,4.])),2)
        trial = self.run_arm('incomplete',True)
        trial['row']['cases'].pop('e_high')
        self.assertIn('incomplete perturbation panel',metrics.compare(trial,trial)['reasons'])


if __name__ == '__main__':
    unittest.main()
