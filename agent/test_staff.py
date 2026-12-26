"""Staff snapshots must remain dated, scoped and separate from live players."""
import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import staff
import staff_roles


class StaffTests(unittest.TestCase):
    def setUp(self):
        self.rose = SimpleNamespace(players=[SimpleNamespace(uid=5, team_addr=7)], game_date=datetime.date(2026, 10, 10))
        self.data = {'rows': [staff.normalise({'id': i, 'name': f'Staff {i:03}',
            'club': 'Rangers FC' if i < 5 else None, 'staffAttrs': {'Aanvallen': 18 if i % 2 else 0}}) for i in range(205)],
            'players': {'5': 'Rangers FC'}, 'source': {'date': '2026-10-09'}}
        self.mock = patch.object(staff, 'snapshot', return_value=self.data)
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def test_club_by_shared_player_identity_and_separate_dates(self):
        result = staff.query({'team': ['7']}, self.rose)
        self.assertEqual(result['total'], 5)
        self.assertEqual(result['default_club'], 'Rangers FC')
        self.assertTrue(result['date_mismatch'])

    def test_no_matching_club_defaults_to_all(self):
        self.assertEqual(staff.query({}, self.rose)['total'], 205)

    def test_unattached_and_pagination(self):
        result = staff.query({'club': ['__free__'], 'page': ['1']}, self.rose)
        self.assertEqual(result['total'], 200)
        self.assertEqual(len(result['rows']), 100)
        self.assertTrue(all(not r['club'] for r in result['rows']))

    def test_unknown_attributes_never_pass_threshold(self):
        result = staff.query({'attribute': ['Attacking'], 'minimum': ['16']}, self.rose)
        self.assertEqual(result['total'], 102)
        self.assertTrue(all(r['attributes']['Attacking'] == 18 for r in result['rows']))

    def test_unknown_values_sort_last(self):
        for direction in ['asc', 'desc']:
            result = staff.query({'team': ['7'], 'sort': ['Attacking'], 'direction': [direction]}, self.rose)
            self.assertIsNone(result['rows'][-1]['attributes']['Attacking'])

    def test_directory_scores_before_paging_and_exports_conservative_matches(self):
        for r in self.data['rows']:
            r['attributes'].update(Fitness=10, Motivating=10, Determination=10)
        self.data['rows'][150]['attributes'].update(Fitness=19, Authority=15)
        self.data['rows'][6]['attributes']['Fitness'] = None
        params = {'role':['fit'], 'sort':['role_rating'], 'direction':['desc']}
        top = staff.query(params, self.rose)['rows'][0]
        self.assertEqual((top['id'], top['role_rating']['low']), ('150', 4.5))
        self.assertEqual(staff.query(params | {'min_stars':['4']}, self.rose, export=True), [150])
        self.assertEqual(staff.query(params | {'page':['2']}, self.rose)['rows'][-1]['id'], '6')
        by_fitness = params | {'role':['scout'], 'sort':['stars:fit']}
        top = staff.query(by_fitness, self.rose)['rows'][0]
        self.assertEqual((top['id'], top['stars']['fit']['low']), ('150', 4.5))
        self.assertEqual(set(top['stars']), set(staff_roles.CATEGORIES))
        self.assertIsNone(top['stars']['gk'])
        self.assertIsNone(top['role_rating'])
        self.assertEqual(staff.query(by_fitness | {'direction':['asc']}, self.rose, export=True)[-1], 6)
        self.assertNotIn('stars', self.data['rows'][0])
        self.assertNotIn('role_rating', self.data['rows'][0])
        with self.assertRaises(ValueError):
            staff.query({'role':['scout'], 'min_stars':['4']}, self.rose)

    def test_role_formula_matches_fm27_database_arteta(self):
        attributes = {'Attacking':14, 'Defending':11, 'Tactical':16, 'Technical':15,
                      'Possession':18, 'Set pieces':16, 'Tactical knowledge':17, 'Fitness':7,
                      'Goalkeeping':1, 'Motivating':19, 'Authority':16, 'Determination':18}
        expected = {'at':79, 'ac':78, 'dt':73, 'dc':72, 'pt':85, 'pc':83, 'sp':84, 'fit':56, 'gk':38}
        for key, points in expected.items():
            r = staff_roles.rating(attributes, key)
            self.assertEqual((r['points_low'], r['points_high']), (points, points))
            self.assertEqual(r['low'], min(5, (points // 10 + 1) / 2))
        self.assertEqual(staff_roles.rating(attributes, 'sp', human=True)['points_low'], 83)
        del attributes['Authority']
        self.assertEqual(staff_roles.rating(attributes, 'at'), dict(low=3.5, high=4.5, points_low=69, points_high=82))
        self.assertIsNone(staff_roles.rating({'GK handling':20}, 'gk'))
        self.assertIsNone(staff_roles.rating({'Judging ability':19}, 'scout'))
        self.assertEqual(staff_roles.rating({'Physiotherapy':17}, 'physio')['low'], 17)

    def test_missing_snapshot_does_not_return_stale_rows(self):
        with patch.object(staff, 'snapshot', side_effect=FileNotFoundError()):
            result = staff.query({}, self.rose)
        self.assertFalse(result['available'])
        self.assertEqual(result['rows'], [])

    def test_invalid_filter_rejected(self):
        with self.assertRaises(ValueError):
            staff.query({'minimum': ['21']}, self.rose)

    def test_combined_filters_run_before_pagination(self):
        for i, row in enumerate(self.data['rows']):
            row.update(age=30 + i % 20, ca=100 + i % 30, wage=i * 100)
        filters = '{"age":{"min":35,"max":45},"ca":{"min":110},"wage":{"max":18000},"attr:Attacking":{"min":17}}'
        result = staff.query({'filters': [filters]}, self.rose)
        expected = [r for r in self.data['rows'] if 35 <= r['age'] <= 45 and r['ca'] >= 110 and r['wage'] <= 18000 and r['attributes']['Attacking'] == 18]
        self.assertEqual(result['total'], len(expected))
        self.assertEqual({r['id'] for r in result['rows']}, {r['id'] for r in expected})

    def test_unknown_age_excluded_and_inverted_ranges_rejected(self):
        self.assertEqual(staff.query({'filters': ['{"age":{"max":40}}']}, self.rose)['total'], 0)
        for filters in ['{"age":{"min":50,"max":20}}', '{"ca":{"min":"10"}}', '{"wage":{"max":NaN}}']:
            with self.assertRaises(ValueError):
                staff.query({'filters': [filters]}, self.rose)

    def test_contract_uses_snapshot_date_not_live_date(self):
        self.data['rows'][0]['expires'] = '2026-10-09'
        result = staff.query({'filters': ['{"contract":"expiring"}']}, self.rose)
        self.assertEqual(result['total'], 1)

    def test_my_club_requires_confirmed_identity(self):
        self.assertEqual(staff.query({'team': ['7'], 'club': ['*'], 'filters': ['{"club":"__mine__"}']}, self.rose)['total'], 5)
        self.assertEqual(staff.query({'filters': ['{"club":"__mine__"}']}, self.rose)['total'], 0)


if __name__ == '__main__':
    unittest.main()
