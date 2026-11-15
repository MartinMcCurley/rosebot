"""Regression checks for the research index and its optional selection path."""
import copy
import datetime
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import matchlab
import selection
import world


def player(n=1):
    raw = {a: 60 for a in engine.fm26.ATTRIBUTES + engine.fm26.PERSON_ATTRIBUTES}
    return SimpleNamespace(raw=raw, attributes={a: 12 for a in raw}, positions={'DC': 20, 'ST': 20},
                           ca=100, pa=150, address=n, uid=n, name=str(n), full_name=str(n),
                           dob=datetime.date(2000, 1, 1), club='Rangers')


class MatchLabTests(unittest.TestCase):
    def test_active_meta_selection_and_world_defaults_use_matchlab(self):
        a, b = player(1), player(2)
        a.positions = b.positions = {'GK': 20}
        a.raw['Agility'] = 90
        b.raw['Determination'] = 90
        slot = ('GK', 'BGK', 'SK', ['GK'])
        self.assertEqual(engine.meta_score(a, 'GK'), matchlab.score(a.raw, 'GK'))
        self.assertEqual(engine.best_position(a), ('GK', matchlab.score(a.raw, 'GK')))
        self.assertIs(selection.assign([a, b], [slot])['GK'], a)
        ranks = world.Rankings([a, b], datetime.date(2026, 10, 10))
        self.assertEqual(ranks.summary(a, slot)['rank'], 1)
        self.assertEqual(ranks.summary(a, slot, tactical=False)['rank'], 1)

    def test_scale_hand_calculation_and_subprecision(self):
        raw = player().raw
        for pos in matchlab.POSITIONS:
            self.assertAlmostEqual(matchlab.score(raw, pos), 60)
            self.assertAlmostEqual(matchlab.score({a: 100 for a in raw}, pos), 100)
        raw['Agility'] = 75
        self.assertAlmostEqual(matchlab.score(raw, 'GK'), (75*.93 + 60*(.76+.23+.15+.13+.11))/2.31)
        before = matchlab.score(raw, 'ST')
        raw['Pace'] += 1
        self.assertGreater(matchlab.score(raw, 'ST'), before)

    def test_position_specific_marginal_effects(self):
        base = player().raw
        def change(attr, pos):
            modified = {**base, attr: 65}
            return matchlab.score(modified, pos) - matchlab.score(base, pos)
        self.assertGreater(change('JumpingReach', 'DC'), change('JumpingReach', 'DM'))
        self.assertGreater(change('Finishing', 'ST'), change('Finishing', 'DC'))
        self.assertGreater(change('Agility', 'GK'), change('Reflexes', 'GK'))
        self.assertGreater(change('Reflexes', 'GK'), change('Determination', 'GK'))

    def test_missing_invalid_and_zero_weight_attributes(self):
        raw = player().raw
        for value in (None, 0, 101, math.nan, math.inf):
            self.assertIsNone(matchlab.score({**raw, 'Agility': value}, 'GK'))
        del raw['Finishing']
        self.assertIsNone(matchlab.score(raw, 'ST'))
        self.assertIsNotNone(matchlab.score(raw, 'DL'))

    def test_natural_preference_and_no_familiarity_in_meta(self):
        raw = player().raw
        raw['JumpingReach'] = 100
        self.assertEqual(matchlab.best(raw, {'DM': 20, 'DC': 19})[0], 'DM')
        self.assertEqual(matchlab.best(raw, {'DC': 15}), matchlab.best(raw, {'DC': 19}))
        self.assertEqual(matchlab.best(raw, {'DC': 14}), (None, None))

    def test_work_rate_flag_not_linear_reward(self):
        raw = player().raw
        before = matchlab.score(raw, 'ST')
        raw['WorkRate'] = 44
        self.assertTrue(matchlab.warnings(raw, 'ST'))
        self.assertEqual(matchlab.score(raw, 'ST'), before)
        raw['WorkRate'] = 45
        self.assertFalse(matchlab.warnings(raw, 'ST'))
        raw['WorkRate'] = 100
        self.assertEqual(matchlab.score(raw, 'ST'), before)

    def test_selection_and_world_cache_keep_models_separate(self):
        a, b = player(1), player(2)
        a.positions = b.positions = {'GK': 20}
        a.raw['Agility'] = 90
        b.raw['Determination'] = 90
        slot = ('GK', 'BGK', 'SK', ['GK'])
        self.assertIs(selection.assign([a, b], [slot], model='matchlab')['GK'], a)
        self.assertIs(selection.assign([a, b], [slot], model='grf')['GK'], b)
        ranks = world.Rankings([a, b], datetime.date(2026, 10, 10))
        self.assertEqual(ranks.summary(a, slot, model='matchlab')['rank'], 1)
        self.assertEqual(ranks.summary(b, slot, model='grf')['rank'], 1)
        original = engine.meta_score(a, 'GK')
        selection.explain(a, slot, 'matchlab')
        self.assertEqual(engine.meta_score(a, 'GK'), original)

    def test_phase_mapping_familiarity_and_missing_exclusion(self):
        p = player()
        p.positions = {'AMC': 20, 'MC': 10}
        slot = ('AMCL', 'CHM', 'CM', ['AMC'], '', 0, 0, 0, 0, ['MC'])
        report = selection.explain(p, slot, 'matchlab')
        self.assertTrue(report['eligible'])
        self.assertEqual([d['profile'] for d in report['phases']], ['Match Lab 13b: AM', 'Match Lab 13b: DM'])
        self.assertAlmostEqual(report['fit'], 56.25)
        del p.raw['Pace']
        self.assertFalse(selection.eligible(p, slot, model='matchlab'))
        self.assertIsNone(matchlab.describe(p.raw, p.positions)['score'])
        with self.assertRaises(ValueError):
            selection.phase_score(p, 'AMC', 'CHM', 'unknown')


if __name__ == '__main__':
    unittest.main()
