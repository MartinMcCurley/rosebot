"""Coaching star bands, specialist eligibility, and whole-team lead allocation."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import coaching


class CoachingTests(unittest.TestCase):
    def test_fm27_thresholds_and_weights(self):
        self.assertEqual([coaching.stars(n) for n in [15, 29, 30, 179, 180, 269, 270, 300]],
                         [0.5, 0.5, 1, 3, 3.5, 4.5, 5, 5])
        attrs = dict.fromkeys(coaching.MENTAL, 10)
        attrs.update({'Attacking': 20, 'Possession': 20, 'Tactical': 5,
                      'Set pieces': 20, 'Tactical knowledge': 5})
        c = dict(job='Coach', assigned={}, attributes=attrs, newer_attributes=False)
        for key, expected in [('at', 3.5), ('pt', 3), ('sp', 3.5)]:
            self.assertEqual(coaching.estimate(c, key)['low'], expected)
        attrs.pop('Authority')
        self.assertLess(coaching.estimate(c, 'at')['low'], coaching.estimate(c, 'at')['high'])
        self.assertIsNone(coaching.estimate(c, 'gk'))

    @patch.object(coaching.staff, 'snapshot', side_effect=FileNotFoundError())
    def test_recorded_pool_works_offline(self, _):
        data = coaching.report({})
        pool = {c['id']: c for c in data['coaches']}
        self.assertEqual(len(pool), 15)
        self.assertEqual(sum(c['squad'] == 'U21' and c['included'] for c in pool.values()), 4)
        self.assertEqual([a['current'] for a in data['categories']], [3, 2.5, 3.5, 2.5, 3, 2.5, 4, 4, 2.5])
        self.assertEqual(len({a['lead'] for a in data['categories']} - {None}), 9)
        for c in pool.values():
            if c['job'] in coaching.SPECIALISTS:
                self.assertEqual([k for k, rating in c['ratings'].items() if rating], [coaching.SPECIALISTS[c['job']]])
        excluded = coaching.report({'exclude': list(pool)})
        self.assertTrue(all(a['lead'] is None for a in excluded['categories']))

    def test_competing_categories_use_best_combination(self):
        def candidate(uid, at, ac):
            return dict(id=uid, assigned={}, ratings={k: dict(low=n, high=n) for k,n in [('at',at),('ac',ac)]})
        result = coaching.choose_leads([candidate('both', 5, 5), candidate('one', 4.5, 2)],
                                       dict.fromkeys(coaching.CATEGORIES, 3))
        self.assertEqual(result, {'ac':'both', 'at':'one'})

    def test_export_scope_and_new_coach_opt_in(self):
        def row(uid, name, job, club):
            return dict(id=uid, name=name, job=job, club=club,
                        attributes=dict(Fitness=18, Determination=18, Motivating=18))
        club = coaching.CAPTURE['club']
        data = dict(source=dict(game='FM27', date='2026-10-09'), rows=[
            row('2002113255', coaching.CAPTURE['manager'], 'Manager', club),
            row('new', 'Other coach', 'Fitness coach', club), row('rival', 'Rival', 'Coach', 'Celtic FC')])
        with patch.object(coaching.staff, 'snapshot', return_value=data):
            report = coaching.report({})
            self.assertFalse(next(c for c in report['coaches'] if c['id']=='new')['included'])
            report = coaching.report({'include':['new','rival']})
            self.assertTrue(next(c for c in report['coaches'] if c['id']=='new')['included'])
            self.assertFalse(any(c['id']=='rival' for c in report['coaches']))
            data['rows'].pop(0)
            self.assertIsNone(coaching.report({})['source_date'])

    def test_new_export_missing_goalkeeping_preserves_observed_solo_evidence(self):
        coach = dict(job='Goalkeeping coach', assigned={'gk':4}, newer_attributes=True,
                     attributes={'GK handling':12, 'GK shot stopping':16, 'GK distribution':10})
        self.assertEqual(coaching.estimate(coach, 'gk'), {'low':4, 'high':4, 'observed':True})


if __name__ == '__main__':
    unittest.main()
