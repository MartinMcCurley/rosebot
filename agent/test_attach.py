"""Windows lifecycle regressions; fake process access, no game required."""
from pathlib import Path
import sys
import threading
import datetime
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoseAI/ui"))
import engine
import server


class AttachTests(unittest.TestCase):
    def test_primary_pointer_outside_a_player_is_rejected_before_team_lookup(self):
        rose = engine.Rose()
        rose.build, rose.module_base = engine.builds.FM27_2711, 0x180000000
        first = 0x10000
        size = engine.fm26.RECORD_SIZE
        genuine = bytearray(size)
        genuine[:8] = (rose.module_base + rose.build.player_vtable).to_bytes(8, 'little')
        genuine[648:656] = rose.build.player_person_signature(rose.module_base)
        stray = bytearray(genuine)
        stray[648:656] = bytes(8)
        stray[304:312] = bytes([255]) * 8
        with patch.object(rose, '_read', return_value=stray + genuine), \
             patch.object(rose, '_read_contracts'), patch.object(rose, '_read_names'), \
             patch.object(rose, '_read_clubs') as clubs:
            players = rose._parse_players(None, [first, first + size])
        self.assertEqual([p.address for p in players], [first + size])
        clubs.assert_called_once_with(None, players)

    def test_uninitialised_reputation_cannot_poison_market_curve(self):
        rose = engine.Rose()
        rose.players = ([SimpleNamespace(ca=1, reputation_current=65535)] * 30 +
                        [SimpleNamespace(ca=100, reputation_current=4000)] * 25 +
                        [SimpleNamespace(ca=150, reputation_current=7000)] * 25)
        rose._fit_market()
        self.assertEqual(rose.rep_curve, {100: 4000, 150: 7000})
        self.assertEqual(rose.expected_ca(7000), 150)

    def test_day_change_discovers_population_again(self):
        rose = engine.Rose()
        rose.pid, rose.module_base, rose.build = 123, 456, engine.builds.FM27
        rose._addrs = [10000]
        rose.game_date = datetime.date(2026, 7, 1)
        new_date = datetime.date(2026, 7, 3)
        def attach():
            with rose.lock:
                rose.players = [object(), object()]
                rose.game_date = new_date
                return True
        with patch.object(engine.k32, "OpenProcess", return_value=100), \
             patch.object(engine.k32, "CloseHandle") as close, \
             patch.object(rose, "_module_base", return_value=456), \
             patch.object(engine.builds, "detect_build", return_value=rose.build), \
             patch.object(engine.builds, "read_game_date", return_value=new_date), \
             patch.object(rose, "attach", side_effect=attach) as full:
            self.assertTrue(rose.refresh())
            full.assert_called_once()
            self.assertTrue(rose.last_refresh["full"])
            self.assertEqual(rose.last_refresh["days"], 2)
            self.assertEqual(rose.last_refresh["players"], 2)
            close.assert_called_once_with(100)

    def test_failed_attach_discards_old_snapshot_and_busy_state(self):
        rose = engine.Rose()
        rose.players = [object()]
        rose._addrs = [123]
        rose.human_managers = [456]
        with patch.object(engine, "find_fm", return_value=(None, None)):
            self.assertFalse(rose.attach())
        self.assertFalse(rose.busy)
        self.assertFalse(rose.players)
        self.assertFalse(rose._addrs)
        self.assertFalse(rose.human_managers)

    def test_refresh_can_reattach_under_lock_and_closes_handle_once(self):
        rose = engine.Rose()
        rose.pid, rose.module_base, rose.build = 123, 456, engine.builds.FM27
        rose._addrs = [10000]
        rose._vtable = 789
        called = []

        def attach():
            with rose.lock:
                called.append(True)
                return True

        with patch.object(engine.k32, "OpenProcess", return_value=100), \
             patch.object(engine.k32, "CloseHandle") as close, \
             patch.object(rose, "_module_base", return_value=456), \
             patch.object(engine.builds, "detect_build", return_value=rose.build), \
             patch.object(engine.builds, "read_game_date", return_value=None), \
             patch.object(rose, "_read", return_value=b""), \
             patch.object(rose, "attach", side_effect=attach):
            worker = threading.Thread(target=rose.refresh, daemon=True)
            worker.start()
            worker.join(2)
            self.assertFalse(worker.is_alive(), "refresh deadlocked while reattaching")
            self.assertEqual(called, [True])
            close.assert_called_once_with(100)

    def test_only_no_marty_no_party_manager_is_selected(self):
        manager = {"name": "New Career Name", "team": "0x123", "club": "RAN"}
        self.assertIsNone(server.find_user_manager([manager]))
        self.assertIsNone(server.find_user_manager(
            [manager, {"name": "Another Human", "team": "0x456", "club": "Other"}]))
        martin = {"name": "No Marty No Party McCurley", "team": "0x789", "club": "Ranger"}
        self.assertEqual(server.find_user_manager([manager, martin]), martin)


if __name__ == "__main__":
    unittest.main()
