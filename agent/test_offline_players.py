"""A disconnected scout keeps dated observations isolated from the live reader."""
import datetime as dt
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'RoseAI/ui'))
import engine
import offline_players
import selection


class PlayerArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.archive = offline_players.Archive(temp.name, 'test-career', 21, 'config:test')
        self.player = engine.fm26.Player(100, 42, 125, 145, dt.date(2002, 11, 14), 183, 4000, 4100, 4200,
                                         first_name='Alex', last_name='Test', gender='men', club='Test FC',
                                         positions={'ST':20}, raw={'Finishing':73}, attributes={'Finishing':15},
                                         contract_expiry=dt.date(2029,6,30), contract_addr=3)
        self.meta = dict(scope='test-career', club_uid=21, date='2027-01-04', stamp=11.2, count=1,
                         build='FM27 test', source='Rosebot full scan', tactic={})
        self.groups = dict(own=[100], clubs=dict(rows=[{'uid':21}], members={'21':[100],'22':[]}),
                           loan_directions={100:'out'},
                           role_performance=dict(available=True, players={selection.player_key(self.player):{'minutes':123}}))

    def test_versioned_roundtrip_raw_and_display_levels_identity_clubs_and_scopes(self):
        self.archive._write(self.meta, self.groups, [self.player])
        self.assertEqual(self.archive.metadata(), self.meta)
        pop = self.archive.read('11.2')
        p, = pop.players
        self.assertEqual(p, self.player)
        self.assertEqual(pop.today(), dt.date(2027,1,4))
        self.assertEqual(pop.by_key[selection.player_key(self.player)], p)
        self.assertEqual(pop.by_address[100], p)
        self.assertEqual(pop.member_addresses(21), {100})
        self.assertEqual(pop.member_addresses(22), set())
        self.assertEqual(pop.role_performance, self.groups['role_performance'])
        self.assertEqual(pop.loan_directions, {100:'out'})
        self.assertIs(pop, self.archive.read())
        with self.assertRaisesRegex(ValueError,'changed'):
            self.archive.read('12.4')
        with self.assertRaisesRegex(ValueError,'different career'):
            offline_players.Archive(self.directory,'other',22,'config:other').read()
        with self.assertRaisesRegex(ValueError,'no verified roster'):
            pop.member_addresses(999)

    def test_old_archive_never_reads_unapproved_pickle_or_crosses_careers(self):
        (self.directory / offline_players.LEGACY_NAME).write_bytes(b'untrusted')
        self.assertIsNone(self.archive.metadata())
        rangers = offline_players.Archive(self.directory, 'FM27:1570:No Marty No Party', 1570, 'config:fm27_rangers_2413')
        with patch.object(offline_players._LegacyReader,'load',side_effect=AssertionError('must not deserialize')):
            with self.assertRaisesRegex(ValueError,'fingerprint'):
                rangers.read()

    def test_older_club_names_follow_playing_team_of_loanees_and_fail_closed(self):
        home = replace(self.player,address=1,team_addr=100,contract_team_addr=100,club='Hom')
        away = replace(home,address=2,team_addr=200,contract_team_addr=200,club='Awa')
        loan = replace(home,address=3,team_addr=200,contract_team_addr=100,club='Awa')
        unclear = replace(home,address=4,team_addr=300,contract_team_addr=100,club='X')
        clubs = {'rows':[{'uid':21,'name':'Home FC'},{'uid':22,'name':'Away FC'}],
                 'members':{'21':[1,3,4],'22':[2]}}
        population = offline_players.Population(self.meta,[home,away,loan,unclear],clubs,[])
        population.recover_club_names()
        self.assertEqual([p.club_label for p in population.players],['Home FC','Away FC','Away FC','X'])
        clubs['members']['22'].append(1)
        population.recover_club_names()
        self.assertEqual(home.club_label,'Hom')

    def test_incomplete_write_preserves_previous_snapshot(self):
        self.archive._write(self.meta, self.groups, [self.player])
        with patch.object(offline_players,'_encode',side_effect=ValueError('bad record')):
            with self.assertRaisesRegex(ValueError,'bad record'):
                self.archive._write({**self.meta, 'stamp':22}, self.groups, [self.player])
        self.assertEqual(self.archive.read().loaded_at,11.2)
        self.assertFalse(list(self.directory.glob('*.tmp')))

    def test_full_scan_is_written_once_and_keeps_existing_membership_without_club_directory(self):
        reader = SimpleNamespace(players=[self.player], loaded_at=1000.0, attached_at=1000.0,
                                 game_date=dt.date(2027,1,4), build=SimpleNamespace(name='FM27'))
        analysis = dict(tactic_index='rose', tactic_document=None, analysis_shape=[], shape=[],
                        budget={'transfer_budget': 0, 'wage_ceiling': 300, 'wage_committed': 350},
                        club_squad=[{'addr':'0x64'}], role_performance=self.groups['role_performance'])
        # Hold the archive lock long enough to obtain the new writer before it finishes.
        with self.archive.lock:
            self.archive.schedule(reader, analysis, lambda:None)
            writer = self.archive.worker
        writer.join(5)
        self.assertFalse(writer.is_alive())
        self.assertEqual(self.archive.read().member_addresses(21),{100})
        self.assertIsNone(self.archive.read().directory())
        self.assertEqual(self.archive.read().managed_budget,analysis['budget'])
        self.assertIsNone(self.archive.read().loan_directions)
        mtime = self.archive.path.stat().st_mtime_ns
        self.archive.schedule(reader, analysis)
        self.assertIsNone(self.archive.worker)
        reader.loaded_at += 100
        self.archive.schedule(reader, analysis)
        self.assertEqual(self.archive.path.stat().st_mtime_ns,mtime)
