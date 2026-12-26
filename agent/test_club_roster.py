"""Club roster membership must not leak players from similarly named clubs."""
from pathlib import Path
from datetime import date
from types import SimpleNamespace
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import manager
import rosters


class ClubRosterTests(unittest.TestCase):
    def test_outgoing_loans_stay_in_roster_but_leave_selection_prospects_and_recruitment(self):
        from test_scouting import player
        ours, other = 100, 200
        senior, borrower = 1000, 2000
        home, incoming, away, away_backup = [player(i, positions={'AMC':20,'ST':20}) for i in range(1,5)]
        for p, strength, club_team, playing in [(home,55,senior,senior),(incoming,80,borrower,senior),
                                                (away,99,senior,borrower),(away_backup,98,senior,borrower)]:
            p.team_addr, p.contract_team_addr = playing, club_team
            p.raw = dict.fromkeys(p.raw,strength)
            p.ca, p.pa = strength+50, 199 if playing==borrower else 155
        rose = manager.engine.Rose()
        rose.players, rose.game_date = [home,incoming,away,away_backup], date(2026,7,1)
        rose.rosters = rosters.Membership({ours:{senior},other:{borrower}},
                    {senior:{p.address for p in rose.players},borrower:{away.address,away_backup.address}})
        key = manager.selection.player_key
        saved = {'pins':{'AMC':key(away)},'backups':{'AMC':key(away_backup)}}
        addresses = {away.address,away_backup.address}
        with patch.object(rose,'u64',side_effect=lambda a:{senior+48:ours,borrower+48:other}.get(a,0)), \
             patch.object(manager.role_live_stats,'report',return_value={}) as report:
            analysis = manager.analyse(rose,senior,controls=saved)
        self.assertEqual({p.address for p in report.call_args.args[1]}, {p.address for p in rose.players})
        fields = {p['key']:p for p in analysis['club_squad']}
        self.assertEqual(fields[key(away)]['loan_direction'],'out')
        self.assertFalse(fields[key(away)]['selected_team'])
        self.assertEqual(fields[key(incoming)]['loan_direction'],'in')
        self.assertEqual({row['key'] for row in analysis['squad']},{key(home),key(incoming)})
        self.assertEqual(saved['pins'],{'AMC':key(away)})
        self.assertEqual(saved['backups'],{'AMC':key(away_backup)})
        self.assertEqual(analysis['controls'],{'pins':{},'backups':{}})
        for rows in analysis['candidates'].values():
            self.assertFalse({r['key'] for r in rows} & {key(away),key(away_backup)})
        picks = {row['key'] for slot in analysis['shape'] for row in slot['choices'] if row}
        self.assertIn(key(incoming),picks)
        self.assertFalse(picks & {key(away),key(away_backup)})
        for rows in [analysis['cover'],analysis['sells'],analysis['loans'],analysis['bargains'],analysis['loans_in'],
                     *(group['targets'] for group in analysis['buys'])]:
            self.assertFalse({int(p['addr'],16) for p in rows} & addresses)

    def test_squad_and_rival_project_at_the_players_best_position(self):
        import server
        from test_scouting import player

        p = player(1, positions={'MR': 20, 'AMC': 15})
        rose = manager.engine.Rose()
        rose.players, rose.game_date = [p], date(2026, 7, 1)
        age = 18
        expected = 99 * server.matchlab.potential_score(p.raw, 'MR', p.ca, p.pa, age) / server.matchlab.score(p.raw, 'MR')
        self.assertGreater(expected, 99)
        analysis = manager.analyse(rose, p.team_addr)
        own, = analysis['club_squad']
        self.assertEqual(own['meta_position'], 'AMC')
        self.assertEqual(own['potential_meta_position'], 'MR')
        self.assertAlmostEqual(own['potential_meta'], expected)
        self.assertEqual(own['meta'], 99)
        for slot in analysis['analysis_shape']:
            candidate, = analysis['candidates'][slot[0]]
            if candidate['eligible']:
                self.assertEqual(candidate['meta'], 99)
                self.assertAlmostEqual(candidate['pitch_potential_meta'], 99 * manager.selection.potential_fit(p, slot, age) /
                                       manager.selection.fit(p, slot))
            else:
                self.assertIsNone(candidate['pitch_potential_meta'])

        rose.rosters = rosters.Membership({200: {p.team_addr}}, {p.team_addr: {p.address}})
        request = SimpleNamespace(path='/api/rival', _send=lambda result: result)
        with patch.object(server, 'ROSE', rose), patch.object(server, 'own_team'), \
             patch.object(rose, 'read_at', return_value=(1569).to_bytes(4, 'little')):
            rival, = server.Handler._get(request)['rows']
        self.assertEqual(rival['meta_position'], 'MR')
        self.assertAlmostEqual(rival['potential_meta'], expected)

    def test_followed_rangers_and_celtic_use_listed_membership(self):
        import server
        def player(addr, team):
            return SimpleNamespace(address=addr, uid=addr, name=str(addr), team_addr=team, dob=None,
                                   ca=90, pa=100, positions={}, raw={}, wage=0, value=0, contract_expiry=None)
        memberships = rosters.Membership({100: {11}, 200: {22}}, {11: {1, 2}, 22: {3}})
        rose = SimpleNamespace(rosters=memberships, players=[player(1, 11), player(2, 22),
                               player(3, 22), player(4, 11)], today=lambda: date(2027, 1, 4),
                               read_at=lambda addr, size: {112:1570, 212:1569}[addr].to_bytes(size, 'little'))
        with patch.object(server, 'ROSE', rose):
            self.assertEqual([p['uid'] for p in server.followed_players(1570)], [1, 2])
            self.assertEqual([p['uid'] for p in server.followed_players(1569)], [3])

    def test_loan_direction_uses_the_employment_owner_and_verified_playing_team(self):
        club, parent = 100, 200
        def player(addr, employer, current):
            return SimpleNamespace(address=addr, contract_team_addr=employer, team_addr=current)
        squad = [
            player(1, 21, 11), player(2, 22, 12),    # borrowed by the senior and youth teams
            player(3, 11, 21), player(4, 12, 22),    # owned and playing away
            player(5, 11, 12), player(6, 12, 11),    # own reserve/senior transfers
            player(7, 11, 21), player(8, 11, 999),   # absent from current team or unknown club
            player(9, 0, 21), player(10, 999, 11),   # unreadable or unknown employer
        ]
        lists = rosters.Membership({club: {11, 12}, parent: {21, 22}},
                                   {11: {1, 3, 5, 6, 7}, 12: {2, 4, 8, 9, 10},
                                    21: {1, 3, 5, 9}, 22: {2, 4}, 999: {8}})
        self.assertEqual(lists.loan_directions(club, squad), {1: 'in', 2: 'in', 3: 'out', 4: 'out'})

    def test_forward_lists_exclude_unlisted_records_and_keep_listed_youth_and_loans(self):
        senior, youth, parent_team = 0x11000, 0x12000, 0x13000
        club, parent_club = 0x21000, 0x22000
        memory = {}
        def vector(addr, start, items):
            end = start + 8*len(items)
            memory[addr] = struct.pack('<3Q', start, end, end)
            memory[start] = struct.pack('<' + 'Q'*len(items), *items)
        def read(addr, size):
            return memory.get(addr, b'')[:size]
        for t,c in ((senior, club), (youth, club), (parent_team, parent_club)):
            memory[t+48] = struct.pack('<Q',c)
        def player(i, team, contract=0):
            return SimpleNamespace(address=0x40000 + i*0x400, team_addr=team, contract_addr=contract)
        starter, phantom, academy, loan, free, contracted = (
            player(0,senior), player(1,senior), player(2,youth), player(3,parent_team),
            player(4,0), player(5,parent_team,123))
        players = [starter,phantom,academy,loan,free,contracted]
        vector(club+24,0x31000,[senior,youth])
        vector(parent_club+24,0x32000,[parent_team])
        vector(senior+56,0x33000,[starter.address,loan.address])
        vector(youth+56,0x34000,[academy.address])
        vector(parent_team+56,0x35000,[loan.address])
        lists = rosters.Membership.read(read, players, (24,56))
        self.assertEqual(lists.retained(players),[starter,academy,loan,free,contracted])
        self.assertEqual(lists.club_members(club),{starter.address,academy.address,loan.address})
        self.assertEqual(lists.team_players[senior],{starter.address,loan.address})
        vector(senior+56,0x33000,[starter.address])
        updated = rosters.Membership.read(read, players, (24,56))
        self.assertNotIn(loan.address,updated.club_members(club))
        self.assertIn(loan, updated.retained(players))
        memory[youth+56]=b''
        with self.assertRaises(rosters.builds.UnsupportedBuild):
            rosters.Membership.read(read, players, (24,56))

    def test_includes_reserves_and_youth_but_rejects_short_name_collisions(self):
        players = [SimpleNamespace(team_addr=team, club=name)
                   for team, name in ((100, 'Ranger'), (200, 'Ranger'),
                                      (200, 'Ranger'), (300, 'Ranger'),
                                      (400, 'Other'), (0, None))]
        reads = []
        def read(address):
            reads.append(address)
            return {148: 900, 248: 900, 348: 999}[address]
        rose = SimpleNamespace(players=players, u64=read)
        self.assertEqual(manager.club_roster(rose, 100, players[:1]), players[:3])
        self.assertEqual(reads, [148, 248, 348])

    def test_unreadable_club_keeps_selected_team_only(self):
        players = [SimpleNamespace(team_addr=team, club='Ranger') for team in (100, 200)]
        rose = SimpleNamespace(players=players, u64=lambda address: 0)
        self.assertEqual(manager.club_roster(rose, 100, players[:1]), players[:1])


if __name__ == '__main__':
    unittest.main()
