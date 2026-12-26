import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import development_history
import selection


class DevelopmentHistoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'history.sqlite3'
        self.raw = {a: 60 for weights in selection.ROLE_WEIGHTS.values() for a in weights}

    def player(self, **changes):
        return {'key':'stable-key', 'attributes':{**self.raw, **changes}}

    def test_same_role_and_dates_ignore_saved_rank_position_and_unrelated_careers(self):
        db = sqlite3.connect(self.path)
        with db:
            db.execute('CREATE TABLE snapshots(scope, created, data)')
            db.execute('CREATE TABLE session_snapshots(captured, data)')
            for scope, stamp, day, players in (
                ('1570:Default career', 1,'2026-07-01',[self.player()]),
                ('1570:Default career', 2,'2026-07-02',[self.player(Finishing=75)]),
                ('1570:Default career:matchlab-13b-gd-v1',3,'2026-07-02',[self.player(Finishing=80)]),
                ('1570:QA review',7,'2026-07-02',[self.player(Finishing=95)]),
                ('1569:Default career',7,'2026-07-02',[self.player(Finishing=50)]),
                ('1570:Default career',8,'2026-07-04',[self.player(),self.player()]),
            ):
                db.execute('INSERT INTO snapshots VALUES (?,?,?)',('FM27:'+scope,stamp,
                    json.dumps({'date':day,'players':players})))
            saved = {'date':'2026-07-03','players':[self.player(Finishing=None)],
                     'celtic':{'date':'2026-07-03','players':[self.player(Finishing=45)]}}
            db.execute('INSERT INTO session_snapshots VALUES (?,?)',(9,json.dumps(saved)))
        db.close()
        data = development_history.report('stable-key','rangers',path=self.path)
        self.assertEqual([p['date'] for p in data['observations']],['2026-07-01','2026-07-02','2026-07-03'])
        before, after, missing = [p['scores'] for p in data['observations']]
        self.assertEqual(before['DLF'],60)
        self.assertAlmostEqual(after['DLF']-before['DLF'],20/selection.ROLE_TOTALS['DLF'])
        self.assertEqual(before['DM'],after['DM'])
        self.assertIsNone(missing['DLF'])
        self.assertEqual(missing['AWB'],60)
        rival = development_history.report('stable-key','celtic','2026-07-02',self.path)
        self.assertEqual(len(rival['observations']),1)
        self.assertLess(rival['observations'][0]['scores']['DLF'],60)

    def test_no_observations_does_not_create_or_write_an_archive(self):
        report = development_history.report('untracked','rangers',path=self.path)
        self.assertEqual(report['observations'],[])
        self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            development_history.report('k','world',path=self.path)
        with self.assertRaises(ValueError):
            development_history.report('k','rangers','not-a-date',self.path)
