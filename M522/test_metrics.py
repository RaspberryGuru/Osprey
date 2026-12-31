"""Paired benchmark gates on synthetic airframes. No CFD or archive required."""
from copy import deepcopy
import json
import unittest

import numpy as np

import metrics
import score517 as score


def arm(cid='one', points=40., seconds=100.):
    poses = dict(cruise=[1., 1., 4.], a_low=[.25, 1., 4.],
                 a_high=[1.75, 1., 4.], e_low=[1., -1., 4.], e_high=[1., 3., 4.])
    cases, conditions = {}, []
    for name, op in poses.items():
        loads = dict(op=op, lift=40., drag=8., pitch=0., cm=0.,
                     steps=320, balanced=(name == 'cruise'))
        cases[name] = loads
        tag = 'center0' if name == 'cruise' else name
        conditions.append(dict(tag=tag, op=op, loads=loads, steps=320, settled=True,
                               elapsed_s=7., total_seconds=6., warm_used=False,
                               fallback_reason=None, fallback_seconds=0.))
    row = dict(id=cid, eligible=True, valid=True, flags=[], score=points, power=150.,
               cases=cases, deficit=0.)
    return dict(row=row, conditions=conditions, seconds=seconds, attempts=1, grid_s=2.,
                gallery_s=1., neutral='same-'+cid, cells=1000, mass_g=4080.,
                cg_mm=[85., 0., -90.], passage=None, prediction={})


class Windows(unittest.TestCase):
    def setUp(self):
        t = np.zeros((320, 7))
        t[:, 0] = np.arange(1, 321)
        t[:, 1:3] = [40., 8.]
        t[::17, 1] += .24
        t[::31, 2] -= .12
        t[:, 5] = np.arange(320)*.0001
        self.trace = t

    def test_same_80_step_windows_at_every_checkpoint(self):
        for n in (160, 200, 240, 280, 320):
            # Shift this prefix to the end of a full production trace.
            # score517 computes 80-record windows at full length.
            aligned = self.trace.copy()
            aligned[-n:, 1:] = self.trace[:n, 1:]
            expected = score.summarize(aligned, 320)
            actual = metrics.summarize(self.trace[:n], n)
            self.assertEqual(actual, dict(expected, steps=n))

    def test_short_gapped_nonfinite_and_unbounded_traces(self):
        with self.assertRaises(score.Unbounded):
            metrics.summarize(self.trace[:159], 159)
        for column, value in [(0, 0.), (1, float('inf')), (5, 5.)]:
            t = self.trace[:240].copy()
            t[-80:, column] = value
            with self.assertRaises(score.Unbounded):
                metrics.summarize(t, len(t))


class Comparison(unittest.TestCase):
    def setUp(self):
        self.pairs = [(arm('one', 41., 180.), arm('one', 41.2, 60.)),
                      (arm('two', 38., 120.), arm('two', 37.9, 90.))]
        self.ref, self.trial = self.pairs[0]

    def hold(self):
        r = metrics.report(self.pairs)
        self.assertEqual(r['decision'], 'HOLD')
        self.assertIsNone(r['qualified_speedup'])
        self.assertIsNone(r['meets_2x'])
        return r

    def test_wall_ratio_is_not_mean_of_ratios(self):
        r = metrics.report(self.pairs)
        self.assertEqual(r['decision'], 'TARGET MET')
        self.assertEqual(r['qualified_speedup'], 2.)
        self.assertEqual(r['raw_evaluations_per_hour'], [24., 48.])
        self.assertEqual(r['rank_agrees'], True)
        json.dumps(r, allow_nan=False)
        self.trial['seconds'] += 1.
        self.assertEqual(metrics.report(self.pairs)['decision'], 'BELOW TARGET')

    def test_one_pair_or_near_tie_cannot_qualify(self):
        self.pairs = self.pairs[:1]
        self.assertIsNone(self.hold()['rank_agrees'])
        self.pairs.append((arm('two', 40.), arm('two', 40.)))
        r = self.hold()
        self.assertEqual(r['near_ties'], [['one', 'two']])
        self.assertTrue(r['rank_agrees'])
        self.assertEqual(r['numerical_screen'], 'PASS')

    def test_score_inversion_even_inside_individual_limits(self):
        self.pairs[1] = (arm('two', 41.1), arm('two', 41.))
        r = self.hold()
        self.assertTrue(all(c['status']=='PASS' for c in r['comparisons']))
        self.assertFalse(r['rank_agrees'])
        self.assertEqual(r['score_inversions'], [['one', 'two']])
        self.assertEqual(r['numerical_screen'], 'HOLD')

    def test_both_sides_of_a_perturbation_are_checked(self):
        for tag in self.trial['row']['cases']:
            for field, key in metrics.FIELDS.items():
                trial = deepcopy(self.trial)
                trial['row']['cases'][tag][key] += 1.1*metrics.LIMITS[field]
                decision = metrics.compare(self.ref, trial)
                self.assertIn(tag+' '+field, decision['reasons'])
                self.assertFalse(decision['within_comparison_limits'])
        for i, field in enumerate(('alpha_deg', 'elevator_deg', 'thrust_per_disk_N')):
            trial = deepcopy(self.trial)
            trial['row']['cases']['a_high']['op'][i] -= 1.1*metrics.LIMITS[field]
            self.assertIn('a_high '+field, metrics.compare(self.ref, trial)['reasons'])

    def test_changed_screening_and_untrimmed(self):
        self.trial.update(mass_g=4090., passage={'flow_status': 'reverse'})
        self.trial['row'].update(eligible=False, deficit=1., power=152., score=39.,
                                 flags=['off trim'])
        del self.trial['row']['cases']['e_high']
        self.trial['conditions'].pop()
        c = self.hold()['comparisons'][0]
        for reason in ['eligibility changed', 'untrimmed', 'screening flags changed',
                       'duct flow changed direction', 'different neutral geometry or mass',
                       'incomplete perturbation panel', 'cruise power_W', 'cruise score_points']:
            self.assertIn(reason, c['reasons'])

    def test_unsettled_final_conditions_at_cap_prevent_qualification(self):
        for arm_to_change in [self.trial, self.ref]:
            for step in [0, -1]:
                arm_to_change['conditions'][step]['settled'] = False
                c = self.hold()['comparisons'][0]
                self.assertTrue(c['within_comparison_limits'])
                self.assertEqual(c['status'], 'HOLD')
                arm_to_change['conditions'][step]['settled'] = True

    def test_failed_seed_and_superseded_trim_cost_are_retained(self):
        earlier = deepcopy(self.trial['conditions'][0])
        earlier.update(settled=False, fallback_reason='incompatible', fallback_seconds=1.)
        self.trial['conditions'][0]['tag'] = 'center1'
        self.trial['conditions'].insert(0, earlier)
        self.trial['attempts'] = 2
        c = metrics.compare(self.ref, self.trial)
        self.assertEqual(c['status'], 'PASS')
        t = c['timing']['trial']
        self.assertEqual(t['solves'], 6)
        self.assertEqual(t['trim_solves'], 2)
        self.assertEqual(t['cold_retries'], 1)
        self.assertEqual(t['rejected_s'], 1.)
        self.assertEqual(t['solve_and_checks_s'], 36.)

    def test_invalid_pair_contract(self):
        for bad in [[], [(self.ref, arm('wrong'))], self.pairs*2]:
            with self.assertRaises(ValueError):
                metrics.report(bad)
        for key, value in [('attempts', 0), ('seconds', float('nan')),
                           ('seconds', 0.), ('conditions', [])]:
            with self.assertRaises(ValueError):
                metrics.report([(self.ref, dict(self.trial, **{key:value}))])
        self.trial['row']['cases']['e_high']['op'] = [1., 1.]
        with self.assertRaises(ValueError):
            metrics.compare(self.ref, self.trial)


if __name__ == '__main__':
    unittest.main()
