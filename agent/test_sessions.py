"""Real-session provenance, immutable endpoints and like-for-like development."""
import datetime as dt
from contextlib import closing
import time
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import career
import sessions
import matchlab


def player(ca=100, raw=60):
    return {'key': 'stable-id', 'name': 'Rangers player', 'ca': ca, 'pa': 150,
            'positions': {'MC': 20}, 'attributes': {a: raw for terms in matchlab.WEIGHTS.values() for a in terms}}


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / 'history.sqlite3'
        self.addCleanup(self.folder.cleanup)

    def seed(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE snapshots (scope TEXT, stamp TEXT, created REAL, data TEXT)')
            for scope, date, ca in [('FM27:1570:Default career', '2026-10-30', 90),
                                    ('FM27:1570:Default career', '2026-11-11', 100),
                                    ('FM27:1570:Default career', '2026-11-12', 120),
                                    ('FM27:1569:Default career', '2026-11-11', 200)]:
                stamp = dt.datetime.fromisoformat(date+'T23:34:00').timestamp()
                db.execute('INSERT INTO snapshots VALUES (?,?,?,?)', (scope, str(stamp), stamp,
                    json.dumps({'date': '2026-12-01', 'players': [player(ca)], 'recommendations': []})))

    def test_only_real_rangers_first_day_imported_and_not_replaced(self):
        self.seed()
        report = sessions.report(path=self.path)
        self.assertEqual(report['next_number'], 2)
        self.assertIsNone(report['active'])
        self.assertEqual(report['rows'][0]['ca'], 100)
        self.assertAlmostEqual(report['rows'][0]['meta'], matchlab.score(player()['attributes'], 'MC'))
        self.assertEqual(report['sessions'][0]['played_on'], '2026-11-11')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DELETE FROM snapshots')
        self.assertEqual(sessions.report(path=self.path)['rows'][0]['ca'], 100)

    def test_missing_baseline_never_invents_a_snapshot(self):
        report = sessions.report(path=self.path)
        self.assertEqual(report['rows'], [])
        self.assertEqual(report['sessions'][0]['captures'], 0)
        self.assertIsNone(report['sessions'][0]['captured'])

    def test_world_benchmark_movement_is_excluded_from_development(self):
        before = {**player(), 'meta': 99.0, 'meta_scale': 'world-best-99-v1'}
        after = {**before, 'meta': 95.0}
        row, = sessions.development({'players':[after]}, {'players':[before]})
        self.assertEqual(row['meta'], matchlab.score(after['attributes'], 'MC'))
        self.assertEqual(row['meta_development'], 0)
        self.assertEqual(row['meta_growth_pct'], 0)

    def test_celtic_keeps_its_own_provenance_and_session_progress(self):
        self.seed()
        stamp = dt.datetime(2026,11,11,13,11).timestamp()
        sessions.import_celtic_baseline([player(110)], '2026-09-07', stamp, path=self.path)
        rival = sessions.report(path=self.path, club='celtic')
        self.assertEqual(rival['rows'][0]['ca'], 110)
        self.assertEqual(rival['sessions'][0]['captured'], stamp)
        self.assertEqual(rival['sessions'][0]['game_date'], '2026-09-07')
        self.assertEqual(sessions.report(path=self.path)['rows'][0]['ca'], 100)
        sessions.start('2026-11-15', path=self.path)
        sessions.capture(2, time.time()+1, '2026-12-02', [player(101)],
                         celtic=[player(112)], path=self.path, finish=True)
        self.assertEqual(sessions.report(path=self.path,club='celtic')['rows'][0]['deltas']['ca'],2)
        self.assertEqual(sessions.report(path=self.path)['rows'][0]['deltas']['ca'],1)
        with self.assertRaises(ValueError): sessions.report(path=self.path,club='other')

    def test_start_capture_finish_and_endpoints_survive_retention(self):
        self.seed()
        stamp = time.time()
        with patch.object(sessions.time, 'time', return_value=stamp):
            report = sessions.start('2026-11-15', path=self.path)
        self.assertEqual(report['active'], 2)
        with self.assertRaises(ValueError): sessions.start('2026-11-15', path=self.path)
        with self.assertRaises(ValueError): sessions.capture(2, stamp-1, '2026-12-02', [player()], path=self.path)
        with self.assertRaises(ValueError): sessions.capture(1, stamp+1, '2026-12-02', [player()], path=self.path)
        for n in range(40):
            sessions.capture(2, stamp+1+n, '2026-12-02', [player(101, 61)], path=self.path)
        result = sessions.capture(2, stamp+40, '2026-12-02', [player(101, 61)], finish=True, notes='Beat Celtic', path=self.path)
        self.assertIsNone(result['active'])
        self.assertEqual(result['sessions'][1]['captures'], 40)
        self.assertEqual(result['sessions'][0]['captures'], 1)
        self.assertEqual(result['sessions'][1]['notes'], 'Beat Celtic')
        self.assertEqual(result['rows'][0]['deltas']['ca'], 1)
        self.assertAlmostEqual(result['rows'][0]['meta_development'],
                               matchlab.score(player(raw=61)['attributes'], 'MC') - matchlab.score(player()['attributes'], 'MC'))
        self.assertTrue(result['coverage_changed'])
        with self.assertRaises(ValueError): sessions.capture(2, 999, '2026-12-03', [player()], path=self.path)

    def test_fixed_position_and_unknown_potential(self):
        before=player(); after=player(102)
        after['positions']={'ST': 20}; after['pa']=-8
        report=sessions.development({'players':[after]}, {'players':[before]})[0]
        self.assertEqual(report['meta_development'], 0)
        self.assertEqual(report['comparison_position'], 'MC')
        self.assertIsNone(report['pa']); self.assertIsNone(report['headroom'])
        self.assertIsNone(report['potential_used'])

    def test_compare_selection_and_newly_tracked_players(self):
        self.seed()
        with self.assertRaises(ValueError): sessions.report(2, path=self.path)
        with self.assertRaises(ValueError): sessions.report(1, 1, path=self.path)
        with self.assertRaises(ValueError): sessions.start((dt.date.today()+dt.timedelta(days=1)).isoformat(), path=self.path)
        rows=sessions.development({'players':[{**player(), 'key':'new'}]}, {'players':[player()]})
        self.assertEqual([r['kind'] for r in rows], ['joined squad','left squad'])
        self.assertTrue(all(r['meta_development'] is None for r in rows))


class CareerTests(unittest.TestCase):
    def test_only_named_manager_at_the_selected_club_in_fm27(self):
        rose=SimpleNamespace(build=SimpleNamespace(name='FM27 27.0.1'), u64=lambda a: 500,
                             read_at=lambda a,n: career.CLUB_UID.to_bytes(4,'little'))
        managers=[{'name':'Gary', 'team':'0x200'}, {'name':'No Marty No Party McCurley','team':'0x100'}]
        self.assertEqual(career.team_for(rose, managers),256)
        with self.assertRaises(ValueError): career.team_for(rose,managers,512)
        with self.assertRaises(ValueError): career.team_for(rose,managers[:1])
        for other_club in {1569, 1570, 4002011} - {career.CLUB_UID}:
            rose.read_at=lambda a,n: other_club.to_bytes(4,'little')
            with self.assertRaises(ValueError): career.team_for(rose,managers)
        rose.read_at=lambda a,n: career.CLUB_UID.to_bytes(4,'little')
        rose.build.name='FM26'
        with self.assertRaises(ValueError): career.team_for(rose,managers)


if __name__=='__main__': unittest.main()
