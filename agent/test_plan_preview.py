"""The transfer plan uses one club snapshot and the same depth solver as selection."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'RoseAI/ui'))
import anchors
import manager
import planning
import selection
import tactic_config


class WindowPreviewTests(unittest.TestCase):
    def setUp(self):
        slots = tactic_config.validate(json.loads((ROOT / 'tactics/fm27_rangers_2413.json').read_text()))
        self.shape = [next(s for s in slots if selection.role_profile(s) == 'DLF')]
        self.sid = self.shape[0][0]
        self.players = []
        self.starter = self.player('Starter', 75)
        self.backup = self.player('Backup', 60)
        self.target = self.player('Target', 90)
        self.roster = [self.starter, self.backup]
        self.windows = planning.WindowPreviews()
        self.controls = {}
        self.register()

    def player(self, name, value):
        i = len(self.players) + 1
        player = SimpleNamespace(address=i, uid=i, dob='2000-01-01', name=name,
                                 ca=150, raw=dict.fromkeys(selection.ROLE_WEIGHTS['DLF'], value), positions={'ST': 20})
        self.players.append(player)
        return player

    def register(self, loans=None):
        ranks = anchors.Anchors(self.players)
        chart, _ = manager.depth_chart(self.roster, shape=self.shape, controls=self.controls)
        picks = [{'key': selection.player_key(p), 'name': p.name, 'meta': ranks.slot_score(fit, self.shape[0])}
                 for p, fit in chart[self.sid]]
        analysis = dict(analysis_shape=self.shape, controls=self.controls, team='0x111',
                        squad=[dict(addr=hex(p.address)) for p in self.roster],
                        shape=[dict(slot=self.sid, choices=(picks + [None, None])[:2], cover_ok=len(picks) >= 2)],
                        budget=dict(transfer_budget=100, wage_headroom=20))
        if loans:
            analysis['club_squad'] = [dict(addr=hex(p.address),loan_direction=loans.get(p.address))
                                      for p in self.players if p in self.roster or p.address in loans]
        self.token = self.windows.register('career', 123, self.players, ranks, analysis)

    def move(self, kind, player, fee=10):
        return dict(key=selection.player_key(player), name=player.name, kind=kind, fee=fee, wage=2)

    def read(self, moves, include_sales=False):
        return self.windows.evaluate(dict(context=self.token, entries=moves, include_sales=include_sales),
                                     'career', 123, self.players)

    def test_arrival_displaces_starter_into_backup_and_retains_common_benchmark(self):
        moves = [self.move('loan-in', self.target)]
        row = self.read(moves)['preview']['slots'][0]
        self.assertEqual(row['before']['starter'], row['after']['backup'])
        self.assertEqual((row['before']['backup']['name'], row['after']['starter']['meta']), ('Backup', 99))
        self.assertEqual(self.read([])['preview'], None)
        self.assertEqual([p.name for p in self.roster], ['Starter', 'Backup'])

    def test_departure_releases_its_pin_and_promotes_the_only_reserved_backup(self):
        self.controls = {'pins': {self.sid: selection.player_key(self.starter)}, 'backups': {self.sid: selection.player_key(self.backup)}}
        self.register()
        moves = [self.move('sell', self.starter)]
        result = self.read(moves)
        row = result['preview']['slots'][0]
        self.assertTrue(row['before']['covered'])
        self.assertFalse(row['after']['covered'])
        self.assertEqual(row['after']['starter']['name'], 'Backup')
        self.assertIsNone(row['after']['backup'])
        self.assertIn('reservation released', result['preview']['notes'][0])
        self.assertEqual(result['budget']['remaining_fee'], 100)
        self.assertEqual(self.read(moves, include_sales=True)['budget']['remaining_fee'], 110)
        self.assertEqual(len(self.controls['backups']), 1)

    def test_conflicting_moves_unresolved_identities_and_missing_role_facts(self):
        new = self.player('No attributes', 0)
        dup = self.player('Double', 50)
        self.players.append(SimpleNamespace(**{**vars(dup), 'address': 66}))
        moves = [dict(key='old-key', name='Former target', kind='buy'), self.move('buy', self.starter),
                 self.move('loan-out', self.target), self.move('buy', new), self.move('buy', dup)]
        result = self.read(moves)
        row = result['preview']['slots'][0]
        self.assertEqual(row['before'], row['after'])
        notes = ' '.join(result['preview']['notes'])
        for fragment in ['missing from this read', 'Already in the squad', 'Outside the current squad',
                         'No eligible role', 'Ambiguous player']:
            self.assertIn(fragment, notes)
        self.assertEqual(result['budget']['status'], 'unknown')

    def test_wrong_scope_changed_stamp_and_population_invalidate_request(self):
        for scope, stamp, population in [('other', 123, self.players), ('career', 124, self.players),
                                         ('career', 123, list(self.players))]:
            with self.assertRaisesRegex(ValueError, 'club analysis has changed'):
                self.windows.evaluate({'context': self.token}, scope, stamp, population)

    def test_active_and_outgoing_loans_are_distinct_from_club_ownership(self):
        self.windows = planning.WindowPreviews()
        self.register({self.target.address:'out',self.backup.address:'in'})
        for kind in ('buy','loan-in','loan-out'):
            result = self.read([self.move(kind,self.target)],include_sales=True)
            self.assertEqual(result['budget']['remaining_fee'],100)
            self.assertEqual(result['budget']['remaining_wage'],20)
            self.assertEqual(result['preview']['slots'][0]['before'],result['preview']['slots'][0]['after'])
            self.assertIn('Already away on loan',result['preview']['notes'][0])
        sale = self.read([self.move('sell',self.target)],include_sales=True)
        self.assertEqual(sale['budget']['remaining_fee'],110)
        self.assertEqual(sale['preview']['slots'][0]['before'],sale['preview']['slots'][0]['after'])
        self.assertIn('Sale of owned player',sale['preview']['notes'][0])
        borrowed = self.read([self.move('sell',self.backup)],include_sales=True)
        self.assertEqual(borrowed['budget']['remaining_fee'],100)
        self.assertEqual(borrowed['preview']['slots'][0]['after']['backup']['key'],selection.player_key(self.backup))

    def test_retained_pin_and_unavailability_constrain_new_signing(self):
        self.controls = {'pins': {self.sid: selection.player_key(self.starter)},
                         'excluded': [selection.player_key(self.backup)]}
        self.register()
        result = self.read([self.move('buy', self.target)])['preview']['slots'][0]
        self.assertEqual(result['after']['starter']['name'], 'Starter')
        self.assertEqual(result['after']['backup']['name'], 'Target')


if __name__ == '__main__':
    unittest.main()
