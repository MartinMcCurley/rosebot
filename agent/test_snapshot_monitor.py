import datetime as dt
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import season_snapshots
from snapshot_monitor import CalendarMonitor


class MonitorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'archive.sqlite3'
        self.march = dt.date(2027, 3, 24)
        self.june = dt.date(2027, 6, 1)
        build = SimpleNamespace(name='FM27 fixture')
        self.attached = SimpleNamespace(build=build, lock=threading.RLock(), loaded_at=1,
                                        players=[1], game_date=self.march, pid=1)
        self.fresh = SimpleNamespace(build=build, attach=lambda: True, date_source='live game clock',
                                     game_date=self.march, pid=1)
        self.rank = Mock(side_effect=lambda rose, team: {
            'players': [{'key': 'p'}], 'staff': [{'key': 's'}],
            'coverage': {'staff': {'status': 'available', 'date': rose.game_date.isoformat()}}})
        self.monitor = CalendarMonitor(self.attached, self.path, 'Rangers', Mock(return_value=10),
                                       self.rank, lambda: self.fresh)
        self.monitor.clock = lambda reader: reader.game_date

    def test_background_observation_and_restart(self):
        self.monitor.observe()
        self.monitor.observe()
        self.attached.game_date = self.fresh.game_date = dt.date(2027, 5, 31)
        self.monitor.observe()
        self.attached.game_date = self.fresh.game_date = self.june
        self.monitor.observe()
        self.monitor.last_observation = None
        self.monitor.observe()
        self.assertEqual(self.rank.call_count, 2)
        self.assertEqual([row['scheduled_date'] for row in season_snapshots.list_snapshots(self.path, 'Rangers')],
                         ['2027-06-01', None])

    def test_changing_clock_rolls_back_and_retries(self):
        self.monitor.clock = Mock(side_effect=[self.march, self.june])
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.monitor.observe()
        self.assertFalse(season_snapshots.list_snapshots(self.path, 'Rangers'))
        self.monitor.clock = lambda reader: reader.game_date
        self.monitor.observe()
        self.assertEqual(len(season_snapshots.list_snapshots(self.path, 'Rangers')), 1)

    def test_estimate_and_foreign_career_cannot_create_archive(self):
        self.fresh.date_source = 'player-record estimate'
        with self.assertRaises(ValueError):
            self.monitor.observe()
        self.fresh.date_source = 'live game clock'
        self.monitor.own_team.side_effect = ValueError('Wrong career')
        with self.assertRaisesRegex(ValueError, 'Wrong career'):
            self.monitor.observe()
        self.assertFalse(season_snapshots.list_snapshots(self.path, 'Rangers'))
        self.rank.assert_not_called()
