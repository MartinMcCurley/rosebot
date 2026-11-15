"""Men's population regressions, including free agents and fast refresh."""
import datetime
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
from build_configured_sheet import build


class GenderScopeTests(unittest.TestCase):
    def record(self, flag, address=10000):
        data = bytearray(engine.fm26.RECORD_SIZE)
        data[:8] = (789).to_bytes(8, 'little')
        data[0x2a1] = flag
        return bytes(data), engine.fm26.parse_record(data, address, 0x2a1)

    def test_person_flag_is_masked_and_preserves_male_free_agents(self):
        rose = engine.Rose()
        players = [self.record(flag, i)[1] for i, flag in enumerate((0, 0x40, 0x10, 0x50))]
        self.assertTrue(all(p.team_addr == 0 for p in players))
        self.assertEqual(rose._men_only(players), players[:2])
        self.assertEqual(rose.population, {'men': 2, 'women': 2, 'unknown': 0})

    def test_unverified_layout_never_defaults_to_male(self):
        data, male = self.record(0)
        unknown = engine.fm26.parse_record(data)
        rose = engine.Rose()
        self.assertIsNone(unknown.gender)
        self.assertEqual(rose._men_only([male, unknown]), [male])
        with self.assertRaises(engine.builds.UnsupportedBuild):
            rose._men_only([unknown])
        with self.assertRaisesRegex(ValueError, "men's-only"):
            build({'players': [unknown], 'date': datetime.date(2026, 9, 7)}, {})

    def test_attach_and_refresh_filter_before_market_without_losing_records(self):
        rose = engine.Rose()
        blobs = [self.record(0)[0], self.record(0x10)[0]]
        addrs = [10000, 10000 + engine.fm26.RECORD_SIZE]
        parsed = [engine.fm26.parse_record(b, a, 0x2a1) for a, b in zip(addrs, blobs)]
        build_profile = engine.builds.FM27_2701
        seen = []
        with patch.object(engine, 'find_fm', return_value=(123, 'fm.exe')), \
             patch.object(engine.k32, 'OpenProcess', return_value=100), \
             patch.object(engine.k32, 'CloseHandle'), \
             patch.object(rose, '_module_base', return_value=456), \
             patch.object(engine.builds, 'detect_build', return_value=build_profile), \
             patch.object(engine.builds, 'validate_players'), \
             patch.object(engine.builds, 'read_game_date', return_value=None), \
             patch.object(rose, '_sweep', return_value={'players':addrs, 'managers':[]}), \
             patch.object(rose, '_parse_players', return_value=parsed), \
             patch.object(rose, '_read_game_date', return_value=datetime.date(2026,9,7)), \
             patch.object(rose, '_fit_market', side_effect=lambda: seen.append([p.gender for p in rose.players])), \
             patch.object(rose, '_read_names'), patch.object(rose, '_read_contracts'), \
             patch.object(rose, '_read_clubs'), \
             patch.object(rose, '_read', return_value=b''.join(blobs)):
            self.assertTrue(rose.attach())
            self.assertEqual(rose._addrs, addrs)
            rose._vtable = 789
            self.assertTrue(rose.refresh())
            self.assertEqual(rose._addrs, addrs)
            self.assertEqual(rose.last_refresh['lost'], 0)
            self.assertEqual(rose.last_refresh['players'], 1)
            self.assertEqual(seen, [['men'], ['men']])

    def test_club_flag_fallback_and_disagreement_guard(self):
        rose = engine.Rose()
        rose.build = engine.builds.FM27_2701
        data, male = self.record(0)
        unknown = engine.fm26.parse_record(data)
        team, club = 0x20000000000, 0x21000000000
        male.team_addr = unknown.team_addr = team
        memory = {team + engine.fm26.OFF_T_CLUB: club.to_bytes(8, 'little'),
                  club + 0xb9: b'\x01'}
        with patch.object(rose, '_read', side_effect=lambda h,a,n: memory.get(a,b'')), \
             patch.object(engine.fm26, 'read_name', return_value='Club'):
            rose._read_clubs(None, [unknown])
            self.assertEqual(unknown.gender, 'women')
            with self.assertRaisesRegex(engine.builds.UnsupportedBuild, 'disagree'):
                rose._read_clubs(None, [male])


if __name__ == '__main__':
    unittest.main()
