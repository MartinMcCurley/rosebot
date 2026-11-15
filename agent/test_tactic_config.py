"""Two-phase configuration validation and Match Lab eligibility."""
from pathlib import Path
import copy
import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "RoseAI/ui"))
import manager
import tactic_config


class TacticConfigurationTests(unittest.TestCase):
    def setUp(self):
        positions = [("GK", "GK", "GK"), ("DCL", "DC", "DC"),
                     ("DC", "DC", "DC"), ("DCR", "DC", "DC"),
                     ("DML", "DM", "DM"), ("DMR", "DM", "DM"),
                     ("AML", "AML", "WBL"), ("AMCL", "AMC", "AMC"),
                     ("AMCR", "AMC", "AMC"), ("AMR", "AMR", "WBR"),
                     ("ST", "ST", "ST")]
        self.doc = {"id": "test", "name": "Test phases",
                    "applies_to": {"game": "FM27", "club_uid": 1570},
                    "slots": [{"id": sid,
                               "ip": {"position": ip, "role": "W", "x": 50, "y": 50},
                               "oop": {"position": op, "role": "WB", "x": 50, "y": 50}}
                              for sid, ip, op in positions]}
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / "test.json").write_text(json.dumps(self.doc))
        override = patch.object(tactic_config, "DIRECTORY", root)
        override.start()
        self.addCleanup(override.stop)

    def test_wingers_remain_eligible_with_defensive_phase_warning(self):
        shape = tactic_config.validate(self.doc)
        slot = next(s for s in shape if s[0] == "AML")
        self.assertEqual(manager.slot_phases(slot), ("AML", "WBL"))
        self.assertEqual((slot[1], slot[2]), ("W", "WB"))
        player = SimpleNamespace(positions={"AML": 20, "WBL": 5}, raw={}, ca=100)
        with patch.object(manager.engine.matchlab, "score", return_value=75):
            self.assertTrue(manager.slot_eligible(player, slot))
            weak_fit = manager.slot_fit(player, slot)
            player.positions["WBL"] = 20
            self.assertTrue(manager.slot_eligible(player, slot))
            self.assertGreater(manager.slot_fit(player, slot), weak_fit)

    def test_rejects_incomplete_ambiguous_and_invalid_phases(self):
        bad = []
        doc = copy.deepcopy(self.doc); doc["slots"].pop(); bad.append(doc)
        doc = copy.deepcopy(self.doc); doc["slots"][1]["id"] = "GK"; bad.append(doc)
        doc = copy.deepcopy(self.doc); doc["slots"][1]["oop"]["position"] = "GK"; bad.append(doc)
        doc = copy.deepcopy(self.doc); doc["slots"][1]["ip"]["x"] = float("nan"); bad.append(doc)
        doc = copy.deepcopy(self.doc); doc["slots"][1]["ip"]["position"] = "CFD"; bad.append(doc)
        doc = copy.deepcopy(self.doc); doc["id"] = "../outside"; bad.append(doc)
        for document in bad:
            with self.assertRaises(ValueError):
                tactic_config.validate(document)

    def test_preset_cannot_silently_apply_to_another_club_or_game(self):
        rose = SimpleNamespace(build=SimpleNamespace(name="FM27 test"),
                               u64=lambda a: 123,
                               read_at=lambda a, n: (1570).to_bytes(4, "little"))
        self.assertEqual(len(tactic_config.load_for(rose, 1)[0]), 1)
        rose.read_at = lambda a, n: (99).to_bytes(4, "little")
        self.assertEqual(tactic_config.load_for(rose, 1)[0], [])
        rose.read_at = lambda a, n: (1570).to_bytes(4, "little")
        rose.build.name = "FM26 legacy"
        self.assertEqual(tactic_config.load_for(rose, 1)[0], [])


if __name__ == "__main__":
    unittest.main()
