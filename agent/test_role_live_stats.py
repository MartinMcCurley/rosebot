"""Check the FM27 competitive total against its independent competition rows."""
import datetime as dt
from pathlib import Path
import struct
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

root = Path(__file__).resolve().parents[1] / 'RoseAI'
sys.path[:0] = [str(root / 'ui'), str(root / 'src/rose_scanner')]
import role_live_stats as live


def example(league, cup=None, total=None):
    """Synthetic native rows, with null records distinguished from real zeros."""
    parts = [league] + ([cup] if cup else [])
    if total is None:
        total = {k: sum(p.get(k, 0) for p in parts) for k in set().union(*parts)}
    memory = {}
    addresses = []
    for i, part in enumerate((league, cup, None, None, total)):
        if part is None:
            addresses.append(0)
            continue
        entry, detail = 1000 + i * 200, 3000 + i * 200
        header = bytearray(32)
        struct.pack_into('<Q', header, 0, detail if not part.get('missing') else 0)
        struct.pack_into('<H', header, 10, part['minutes'])
        header[12] = part['starts']
        header[15] = part.get('goals', 0)
        header[17] = part.get('conceded', 0)
        data = bytearray(120)
        for key, offset in live.DETAIL.items():
            struct.pack_into('<H', data, offset, part.get(key, 0))
        memory[entry] = bytes(header)
        memory[detail] = bytes(data)
        addresses.append(entry)
    memory[500 + live.SCOPE_POINTERS] = struct.pack('<5Q', *addresses)
    return lambda address, size: memory.get(address, b'')[:size]


class LiveRoleStatsTests(unittest.TestCase):
    def test_2721_reads_season_link_for_players_and_player_coaches(self):
        import engine
        base = 0x180000000
        build = live.builds.FM27_2721
        memory = {base + 0x5884560: struct.pack('<I', 0x07eb14e0)}
        roster = []
        for uid, shift, rva in ((1, 0, 0x4ee6638), (2, 248, 0x5142848)):
            address = uid * 0x10000
            roster.append(SimpleNamespace(address=address, uid=uid, name=str(uid), person_shift=shift,
                                          dob=dt.date(2000, 1, 1), positions={}))
            memory[address] = struct.pack('<Q', base + rva)
            memory[address + live.fm26.OFF_UID + shift] = struct.pack('<I', uid)
            memory[address + live.fm26.OFF_DOB + shift] = struct.pack('<I', (2000 << 16) | 1)
            memory[address + 264] = struct.pack('<Q', 500)
        sample = example({'minutes': 90, 'starts': 1})
        rose = SimpleNamespace(build=build, module_base=base, game_date=dt.date(2027, 8, 12), pid=1,
                               _read=lambda h, a, n: memory[a][:n] if a in memory else sample(a, n))
        with patch.object(engine.k32, 'OpenProcess', return_value=1), patch.object(engine.k32, 'CloseHandle'):
            report = live.report(rose, roster)
            self.assertEqual(set(report['players']), {live.player_key(p) for p in roster})
            rose.build = live.builds.FM27_2710
            self.assertFalse(live.report(rose, roster)['available'])

    def test_distinct_scope_and_percent_denominators(self):
        read = example({'minutes': 90, 'starts': 1, 'crosses': 8, 'crosses_completed': 2,
                        'distance_tenths_km': 100, 'pressures_attempted': 4},
                       {'minutes': 45, 'starts': 1, 'crosses': 2, 'crosses_completed': 1,
                        'distance_tenths_km': 50, 'open_play_key_passes': 3})
        row = live._sample(read, 500, False)
        self.assertEqual(row['minutes'], 135)
        self.assertAlmostEqual(row['metrics']['crosses_p90'], 10 * 90 / 135)
        self.assertEqual(row['metrics']['cross_accuracy_pct'], 30)
        self.assertEqual(row['metrics']['open_play_key_passes_p90'], 2)
        self.assertEqual(row['metrics']['goals_p90'], 0)
        self.assertNotIn('headers_won_pct', row['metrics'])

    def test_keeper_overlay_and_shots_faced(self):
        read = example({'minutes': 90, 'starts': 1, 'conceded': 2, 'shots_faced': 6,
                        'headers_attempted': 2, 'headers_won': 2, 'saves_tipped': 1,
                        'progressive_passes': 2})
        metrics = live._sample(read, 500, True)['metrics']
        self.assertEqual(metrics['saves_p90'], 5)
        self.assertAlmostEqual(metrics['save_pct'], 100 * 5 / 6)
        self.assertEqual(metrics['progressive_passes_p90'], 2)
        self.assertNotIn('headers_won_p90', metrics)
        self.assertNotIn('clearances_p90', metrics)
        partial = example({'minutes': 90, 'starts': 1, 'conceded': 1, 'shots_faced': 4,
                           'headers_attempted': 3},
                          {'minutes': 90, 'starts': 1, 'conceded': 1, 'passes': 20})
        self.assertNotIn('saves_p90', live._sample(partial, 500, True)['metrics'])

    def test_partial_detail_and_unknown_totals(self):
        full = {'minutes': 90, 'starts': 1, 'distance_tenths_km': 105,
                'crosses': 6, 'passes': 40, 'shots': 4}
        reduced = {'minutes': 90, 'starts': 1, 'passes': 30, 'shots': 2}
        metrics = live._sample(example(full, reduced), 500, False)['metrics']
        self.assertNotIn('crosses_p90', metrics)
        self.assertEqual(metrics['shots_p90'], 3)
        metrics = live._sample(example(full, reduced | {'missing': 1}), 500, False)['metrics']
        self.assertNotIn('shots_p90', metrics)
        self.assertIsNone(live._sample(example(full, total=full | {'minutes': 91}), 500, False))
        self.assertIsNone(live._sample(lambda a,n: b'', 500, False))
        inconsistent = example(full, total=full | {'shots': 5})
        self.assertNotIn('shots_p90', live._sample(inconsistent, 500, False)['metrics'])
        self.assertIsNone(live._sample(example({'minutes': 0, 'starts': 0}), 500, False))
        self.assertFalse(live.report(SimpleNamespace(build=None), [])['available'])


if __name__ == '__main__':
    unittest.main()
