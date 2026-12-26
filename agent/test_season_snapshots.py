"""Scheduling, atomic capture and career isolation for the season archive."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI' / 'ui'))
import season_snapshots as archives


def people():
    return {
        'players': [{'key': 'P1', 'rank': 1, 'name': 'Young forward', 'ca': 132, 'pa': 165}],
        'staff': [{'key': 'S1', 'rank': 1, 'name': 'Coach', 'ca': 147, 'pa': 153}],
        'coverage': {'players': {'count': 1}, 'staff': {'scope': 'observed staff'}},
    }


class SeasonSnapshotTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'career.sqlite3'

    def observe(self, day, factory=people, scope='Rangers'):
        return archives.capture_due(self.path, scope, day, factory)

    def test_baseline_and_first_observed_day_past_boundaries(self):
        first = self.observe('2027-03-24')['snapshot']
        self.assertEqual(first['kind'], 'baseline')
        self.assertIsNone(first['scheduled_date'])
        self.assertEqual(first['observed_date'], '2027-03-24')
        self.assertEqual(self.observe('2027-05-31', self.fail)['status'], 'not_due')
        june = self.observe(date(2027, 6, 3))['snapshot']
        self.assertEqual((june['scheduled_date'], june['observed_date']), ('2027-06-01', '2027-06-03'))
        january = self.observe('2028-01-01')['snapshot']
        self.assertEqual(january['scheduled_date'], january['observed_date'])
        history = archives.list_snapshots(self.path, 'Rangers')
        self.assertEqual(history, [january, june, first])
        self.assertNotIn('players', history[0])
        stored = archives.get_snapshot(self.path, 'Rangers', june['id'])
        self.assertEqual((stored['players'], stored['staff'], stored['coverage']),
                         (people()['players'], people()['staff'], people()['coverage']))

    def test_jumps_rewinds_and_independent_careers(self):
        first = self.observe('2027-01-01')['snapshot']
        self.assertEqual(first['scheduled_date'], '2027-01-01')
        later = self.observe('2028-07-04')['snapshot']
        self.assertEqual(later['scheduled_date'], '2028-06-01')
        self.assertEqual(self.observe('2028-01-01', self.fail)['status'], 'older_save')
        self.assertEqual(self.observe('2028-07-04', self.fail)['status'], 'not_due')
        self.assertEqual(len(archives.list_snapshots(self.path, 'Rangers')), 2)
        self.assertIsNone(archives.get_snapshot(self.path, 'Billericay', first['id']))
        self.assertEqual(self.observe('2027-06-01', scope='Billericay')['status'], 'captured')

    def test_bad_data_rolls_back_and_retry_succeeds(self):
        first = self.observe('2027-05-31')['snapshot']
        for problem in ({'staff': [{'name': 'missing identity'}]},
                        {'players': [{'key': 'same'}, {'key': 'same'}]},
                        {'staff': None}, {'coverage': None}):
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                self.observe('2027-06-01', lambda: people() | problem)
        self.assertEqual(archives.list_snapshots(self.path, 'Rangers'), [first])
        self.assertEqual(self.observe('2027-06-01')['status'], 'captured')

    def test_parallel_refreshes_build_one_payload(self):
        calls = []

        def capture():
            calls.append(True)
            return people()

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.observe('2027-06-01', capture), range(4)))
        self.assertCountEqual([result['status'] for result in results], ['captured'] + ['not_due'] * 3)
        self.assertEqual(len(calls), 1)

    def test_only_verified_same_day_staff_supplements_original_players(self):
        day = '2027-06-01'
        pending = people()
        pending.update(staff=[], coverage={**pending['coverage'], 'staff': {'status': 'unavailable'}})
        started = self.observe(day, lambda: pending)
        self.assertEqual(started['status'], 'staff_pending')
        snapshot_id = started['snapshot']['id']
        before = archives.get_snapshot(self.path, 'Rangers', snapshot_id)
        self.assertEqual(self.observe(day, lambda: pending), started)
        self.assertEqual(self.observe('2027-06-02', self.fail)['status'], 'not_due')
        retry = people()
        retry.update(players=[], coverage={'players': {'count': 0},
                                           'staff': {'status': 'available', 'date': '2027-06-02'}})
        self.assertEqual(self.observe(day, lambda: retry), started)
        self.assertEqual(archives.get_snapshot(self.path, 'Rangers', snapshot_id), before)
        retry['coverage']['staff']['date'] = day
        self.assertEqual(self.observe(day, lambda: retry)['status'], 'staff_recovered')
        after = archives.get_snapshot(self.path, 'Rangers', snapshot_id)
        self.assertEqual(after, {**before, 'staff': retry['staff'], 'staff_count': 1,
                                 'coverage': {**before['coverage'], 'staff': retry['coverage']['staff']}})
        self.assertEqual(self.observe(day, self.fail)['status'], 'not_due')
        self.assertEqual(len(archives.list_snapshots(self.path, 'Rangers')), 1)

    def test_unavailable_staff_on_prior_date_stays_unavailable(self):
        pending = people()
        pending.update(staff=[], coverage={'staff': {'status': 'unavailable'}})
        first = self.observe('2027-06-01', lambda: pending)['snapshot']
        self.observe('2028-01-01')
        self.assertEqual(self.observe('2027-06-01', self.fail)['status'], 'older_save')
        self.assertEqual(archives.get_snapshot(self.path, 'Rangers', first['id'])['staff_count'], 0)

    def test_read_only_access_and_date_validation(self):
        self.assertEqual(archives.list_snapshots(self.path, 'Rangers'), [])
        self.assertIsNone(archives.get_snapshot(self.path, 'Rangers', 1))
        for value in (None, '2027-02-31', '2027-03-24T00:00:00', '20270324'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.observe(value, self.fail)
        self.assertFalse(self.path.exists())
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('CREATE TABLE preexisting (id INTEGER)')
        self.assertEqual(archives.list_snapshots(self.path, 'Rangers'), [])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(), [('preexisting',)])


if __name__ == '__main__':
    unittest.main()
