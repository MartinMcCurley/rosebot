"""Staff snapshots must remain dated, scoped and separate from live players."""
import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import staff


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
