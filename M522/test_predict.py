"""Determinism, exclusions and refusal paths for the first-trim estimate."""
import copy
import json
import unittest

import numpy as np

import predict


class Predictor(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads((predict.HERE / 'panel.json').read_text())
        self.candidate = self.cases[0]
        self.rows = predict.load_history()
        self.mass = dict(g=4140., cg=[83., -1.5, -95.])
        self.op, self.info = predict.propose(self.candidate, self.mass)
        self.near = [r for r in self.rows if r['id'] in self.info['neighbors']]

    def fallback(self, *, history=None, exclude=(), candidate=None, reason=''):
        op, info = predict.propose(candidate or self.candidate, self.mass, history, exclude)
        self.assertEqual(op, predict.START)
        self.assertFalse(info['accepted'])
        self.assertIn(reason, info['reason'])
        json.dumps(info, allow_nan=False)

    def test_frozen_panel(self):
        self.assertEqual(len(self.rows), 22)
        for k in ['id', 'key']:
            self.assertTrue(set(r[k] for r in self.rows).isdisjoint(c[k] for c in self.cases))
        supported = [predict.propose(c)[1]['accepted'] for c in self.cases]
        self.assertEqual(supported, [True, True, False])
        report = predict.leave_one_out()
        self.assertEqual(report['accepted'], 5)
        self.assertTrue(np.isfinite(report['accepted_mae_prediction']).all())

    def test_order_and_bounds(self):
        self.assertTrue(self.info['accepted'])
        self.assertTrue(self.info['mass_corrected'])
        self.assertEqual(self.info['support'], 3)
        self.assertAlmostEqual(sum(self.info['weights']), 1.)
        self.assertEqual((self.op, self.info),
                         predict.propose(self.candidate, self.mass, reversed(self.rows)))
        self.assertTrue((abs(np.subtract(self.op, predict.START)) <= predict.MAX_STEP).all())
        self.assertTrue((predict.LOW <= self.op).all() and (self.op <= predict.HIGH).all())
        json.dumps(self.info, allow_nan=False)

    def test_no_test_labels_or_aliases(self):
        # Poison the target, an alias with a stale key, another test-panel
        # member and a renamed duplicate of that reserved member.
        target = dict(self.candidate, cases=None, alpha=float('nan'), eligible=False)
        poison = dict(predict.describe(target, self.mass), op=None, eligible=True)
        alias = dict(poison, id='alias', key='stale')
        blocked = dict(self.near[0], id='holdout', key='withheld', op=None)
        renamed = dict(blocked, id='other')
        rows = [poison, alias, renamed, blocked] + self.rows
        self.assertEqual((self.op, self.info), predict.propose(target, self.mass, rows, ['holdout']))

    def test_insufficient_support(self):
        for rows in [[], self.near[:1], [self.near[0], dict(self.near[0], id='copy')],
                     [dict(r, eligible=False) for r in self.near],
                     [dict(r, guard_ratio=1.01) for r in self.near]]:
            self.fallback(history=rows, reason='insufficient')
        self.fallback(exclude=[r['id'] for r in self.rows])
        self.fallback(candidate=self.cases[-1], reason='insufficient')

    def test_refuse_unbounded_or_conflicting_neighbors(self):
        rows = copy.deepcopy(self.near)
        rows[0]['op'][1] = -4.
        self.fallback(history=rows, reason='disagree')
        rows[0]['op'][1] = float('inf')
        self.fallback(history=rows, reason='unusable')
        for row in rows:
            row['op'][1] = 5.
        self.fallback(history=rows, reason='trust region')

    def test_refuse_invalid_geometry_or_mass(self):
        for change in [dict(tilt=10), dict(prop=9), dict(span=float('nan')), dict(foil='other')]:
            self.fallback(candidate=dict(self.candidate, p=dict(self.candidate['p'], **change)))
        self.mass['g'] = -1.
        self.fallback(reason='unusable')

    def test_observation_gate(self):
        cruise = dict(balanced=True, steps=320, window=80, op=predict.START,
                      guard=dict(lift=.03, drag=.005, pitch=.002),
                      limits=[.2, .05, .01], residual=[0., 0., 0.])
        row = dict(self.candidate, valid=True, eligible=True, cases={'cruise': cruise},
                   mass_g=self.mass['g'], cg_mm=self.mass['cg'])
        self.assertAlmostEqual(predict.observation(row)['guard_ratio'], .2)
        for bad in [dict(row, valid=False), dict(row, eligible=False)]:
            with self.assertRaises(ValueError):
                predict.observation(bad)
        for change in [dict(balanced=False), dict(window=40), dict(steps=160),
                       dict(residual=[.18, 0., 0.]), dict(op=[0., 8., 4.])]:
            with self.assertRaises(ValueError):
                predict.observation(dict(row, cases={'cruise': dict(cruise, **change)}))


if __name__ == '__main__':
    unittest.main()
