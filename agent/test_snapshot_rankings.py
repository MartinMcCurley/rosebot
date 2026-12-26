import datetime as dt
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import fm_staff
import selection
import snapshot_rankings as rankings


DATE = dt.date(2027, 3, 24)


def player(uid, ca, pa, dob):
    name = f'Player {uid}'
    return SimpleNamespace(uid=uid, name=name, full_name=name, club_label='Rangers', dob=dob,
                           ca=ca, pa=pa, positions={'ST': 20}, attributes={'Finishing': 14})


def staff_member(uid, ca=180, pa=185):
    return {'id': str(uid), 'name': f'Staff {uid}', 'club': '', 'job': 'Coach', 'age': 50,
            'ca': ca, 'pa': pa, 'attributes': {'Attacking': 17}}


class SnapshotRankingsTests(unittest.TestCase):
    def test_top_and_prospect_overlap_once_with_stable_keys_and_display_attributes(self):
        oldest = dt.date(1990, 1, 1)
        young = dt.date(2007, 3, 25)
        # Exactly on the upper birthday boundary and exactly below PA cutoff.
        players = [player(1, 170, 180, young), player(2, 150, 156, oldest),
                   player(3, 130, 145, dt.date(2006, 3, 25)),
                   player(4, 110, 155, dt.date(2006, 3, 24)), player(5, 99, 144, young),
                   player(6, 100, 65535, young), player(7, 255, 145, young)]
        players += [player(8, 200, 200, young)] * 2
        rose = SimpleNamespace(players=players, game_date=DATE)
        with patch.object(rankings, 'TOP', 2):
            rows, coverage = rankings._player_rankings(rose)
            again, _ = rankings._player_rankings(SimpleNamespace(players=players[::-1], game_date=DATE))
        self.assertEqual(rows, again)
        self.assertEqual([(r['uid'], r['rank'], r['prospect']) for r in rows],
                         [(1, 1, True), (2, 2, False)] +
                         [(r['uid'], None, True) for r in rows[2:]])
        self.assertEqual({r['uid'] for r in rows[2:]}, {3, 7})
        self.assertEqual(coverage['ambiguous'], 2)
        self.assertEqual(coverage['prospects'], 3)
        self.assertEqual(rows[0]['key'], selection.player_key(players[0]))
        self.assertEqual(rows[0]['attributes'], {'Finishing': 14})
        self.assertEqual(rows[0]['captured'], '2027-03-24')

    def test_world_staff_rank_rechecks_id_and_reads_only_the_leaders(self):
        base, table = 0x10000, 0x20000
        people = [base + 512 * n for n in range(1, 7)]
        ids = [11, 5, 10, 4, 5, 6]
        cas = [198, 200, 198, 198, 199, 201]
        pas = [199, 200, 199, 198, 200, 501]
        memory = bytearray(8 * 512)
        for addr, uid, ca, pa in zip(people, ids, cas, pas):
            struct.pack_into('<Q', memory, addr - base, table)
            struct.pack_into('<I', memory, addr - base + 12, uid)
            struct.pack_into('<HH', memory, addr - base - 38, ca, pa)

        def sweep(handle, needles):
            _, _, handler = needles[table]
            # Make one record straddle the first chunk boundary.
            return {table: [handler(memory[addr-base:], 0, addr) if i == 0 else
                            handler(memory, addr-base, base) for i, addr in enumerate(people)]}

        rose = SimpleNamespace(game_date=DATE, pid=1, module_base=0,
                               build=SimpleNamespace(staff_person_vtables=(table,)), _sweep=sweep,
                               _read=lambda handle, addr, n: memory[addr-base:addr-base+n])
        def decode(read, addr, tables, today):
            i = people.index(addr)
            return staff_member(ids[i], cas[i], pas[i])

        with patch.object(engine, 'k32') as win, patch('builds.read_game_date', return_value=DATE), \
                patch.object(fm_staff, 'staff_row', side_effect=decode) as details:
            result = fm_staff.world_leaders(rose, 2)
            self.assertEqual(result['population'], 6)
            self.assertEqual(result['ambiguous'], 2)
            self.assertEqual([r['id'] for r in result['rows']], ['10', '11'])
            self.assertEqual(details.call_count, 2)
            win.CloseHandle.assert_called_once()
            details.side_effect = lambda *a: staff_member(999)
            with self.assertRaisesRegex(ValueError, 'changed'):
                fm_staff.world_leaders(rose, 2)

    def test_live_rows_keep_archived_prospects_and_own_club_youth_below_pa_floor(self):
        academy = player(10, 55, 105, dt.date(2010, 1, 1))
        academy.address = 10
        graduated = player(11, 100, 155, dt.date(2003, 1, 1))
        other = player(12, 75, 125, dt.date(2008, 1, 1))
        other.address = 12
        rose = SimpleNamespace(players=[academy, graduated, other], game_date=DATE)
        with patch.object(rankings, 'TOP', 0):
            rows, coverage = rankings._player_rankings(rose, {selection.player_key(graduated)}, {10})
        by_uid = {r['uid']: r for r in rows}
        self.assertEqual(set(by_uid), {10, 11})
        self.assertTrue(by_uid[10]['club_youth'])
        self.assertFalse(by_uid[10]['prospect'])
        self.assertTrue(by_uid[11]['followed'])
        self.assertEqual(coverage['club_youth'], 1)

    def test_only_matching_career_and_date_are_eligible_for_export_fallback(self):
        rose = SimpleNamespace(game_date=DATE, loaded_at=100)
        source = {'name': 'Staff directory', 'date': str(DATE), 'game': 'FM27',
                  'managers': [{'name': rankings.career.NAME + ' McCurley',
                                'club': rankings.career.CLUB + ' FC'}]}
        data = {'source': source, 'rows': [staff_member(1), staff_member(2), staff_member(2)]}
        with patch.object(fm_staff, 'world_leaders', side_effect=ValueError('Unsupported build')), \
                patch.object(rankings.staff, 'snapshot', return_value=data):
            rows, coverage = rankings._staff_rankings(rose, None, None)
            self.assertEqual([r['key'] for r in rows], ['staff:1'])
            self.assertEqual(coverage['ambiguous'], 2)
            source['managers'][0]['club'] = 'Other FC'
            rows, coverage = rankings._staff_rankings(rose, None, None)
            self.assertEqual((rows, coverage['status']), ([], 'unavailable'))
            source['date'] = '2027-03-01'
            msg = rankings._staff_rankings(rose, None, None)[1]['message']
            self.assertIn(source['date'], msg)
            pool = Mock(token='staff', snapshot=100)
            pool.resolve.return_value = {'source': {'live': True, 'name': 'FM Staff Recruitment',
                                                    'date': str(DATE)}, 'rows': [staff_member(4)]}
            rows, coverage = rankings._staff_rankings(rose, pool, None)
            self.assertEqual(rows[0]['uid'], 4)
            self.assertIn('filtered', coverage['message'])
            pool.snapshot = 99
            self.assertEqual(rankings._staff_rankings(rose, pool, None)[0], [])

    def test_estimated_date_is_not_archived(self):
        with self.assertRaisesRegex(ValueError, 'dated live'):
            rankings.capture(SimpleNamespace(game_date=DATE, date_source='player-record estimate'))


if __name__ == '__main__':
    unittest.main()
