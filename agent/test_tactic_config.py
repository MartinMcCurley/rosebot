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
import selection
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

    def test_rangers_2413_phase_roles_and_meta_positions(self):
        path = ROOT / "tactics/fm27_rangers_2413.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(document["applies_to"], {"game": "FM27", "club_uid": 1570})
        slots = {slot[0]: slot for slot in tactic_config.validate(document)}
        # FM position, Meta profile, in-possession role, out-of-possession role.
        expected = {
            "GK": ("GK", "GK", "BGK", "GK"),
            "DCL": ("DC", "CB", "BCB", "CB"), "DCR": ("DC", "CB", "BCB", "CB"),
            "WBL": ("WBL", "FB", "AWB", "WB"), "WBR": ("WBR", "FB", "AWB", "WB"),
            "DML": ("DM", "DM", "DM", "DM"), "DMR": ("DM", "DM", "DLP", "DM"),
            "AMC": ("AMC", "AM", "FR", "AM"),
            "STL": ("ST", "ST", "DLF", "CFD"), "ST": ("ST", "ST", "P", "CFD"),
            "STR": ("ST", "ST", "DLF", "CFD"),
        }
        self.assertEqual(slots.keys(), expected.keys())
        self.assertEqual({sid: foot for sid, slot in slots.items() if (foot := selection.required_foot(slot))},
                         {'DCL': 'left', 'DCR': 'right', 'WBL': 'left', 'WBR': 'right'})
        self.assertFalse(any(selection.preferred_foot(slot) for slot in slots.values()))
        for sid, (position, profile, ip_role, oop_role) in expected.items():
            with self.subTest(slot=sid):
                slot = slots[sid]
                self.assertEqual(manager.slot_phases(slot), (position, position))
                self.assertEqual(slot[1:3], (ip_role, oop_role))
                self.assertEqual(manager.engine.matchlab.POSITIONS[manager.slot_position(slot)], profile)

        markers = {s["id"]: s for s in document["slots"]}
        for phase in ("ip", "oop"):
            for line in (("DCL", "DCR"), ("WBL", "DML", "DMR", "WBR"), ("STL", "ST", "STR")):
                xs = [markers[sid][phase]["x"] for sid in line]
                self.assertEqual(xs, sorted(set(xs)))
        for wide, pivot in (("WBL", "DML"), ("WBR", "DMR")):
            self.assertGreater(markers[wide]["ip"]["y"], markers[pivot]["ip"]["y"])
            self.assertEqual(markers[wide]["oop"]["y"], markers[pivot]["oop"]["y"])
        for forward in ("STL", "STR"):
            self.assertGreater(markers["ST"]["ip"]["y"], markers[forward]["ip"]["y"])
            self.assertEqual(markers["ST"]["oop"]["y"], markers[forward]["oop"]["y"])

    def test_rangers_midfield_wingers_in_default_preset(self):
        rose = SimpleNamespace(build=SimpleNamespace(name="FM27"), u64=lambda a: 123,
                               read_at=lambda a, n: (1570).to_bytes(4, "little"))
        with patch.object(tactic_config, "DIRECTORY", ROOT / "tactics"):
            presets, errors = tactic_config.load_for(rose, 1)
        self.assertFalse(errors)
        self.assertEqual(presets[0]["index"], "config:fm27_rangers_22213")
        slots = {slot[0]: slot for slot in presets[0]["shape"]}
        self.assertEqual(slots["GK"][1:3], ("GK", "GK"))
        for wide, pivot, defensive in (("ML", "DML", "WBL"), ("MR", "DMR", "WBR")):
            slot = slots[wide]
            self.assertEqual(manager.slot_phases(slot), (wide, defensive))
            self.assertEqual(slot[1:3], ("W", "WB"))
            self.assertLess(slots[pivot][6], slot[6])
            self.assertLess(slot[6], slots["AMC"][6])
        aznou = SimpleNamespace(positions={"ML": 12, "WBL": 18},
                                raw=dict.fromkeys(selection.ROLE_WEIGHTS["W"], 60))
        aznou.raw.update(LeftFoot=100, RightFoot=55)
        winger = slots["ML"]
        self.assertEqual(selection.role_profile(winger), "W")
        self.assertEqual(selection.role_profile(slots["MR"]), "W")
        score = selection.fit(aznou, winger)
        self.assertIsNotNone(score)
        self.assertEqual(selection.eligible_fit(aznou, winger), score)
        aznou.positions = {}
        self.assertEqual(selection.eligible_fit(aznou, winger), score)
        self.assertTrue(selection.explain(aznou, winger)["eligible"])
        self.assertFalse(selection.eligible(aznou, slots["MR"]))
        # GK is a separate player category even when outfield familiarity is ignored.
        raw = dict.fromkeys(manager.engine.fm26.ATTRIBUTES + manager.engine.fm26.PERSON_ATTRIBUTES, 70)
        winger_only = SimpleNamespace(positions={"GK": 1, "AML": 20}, raw=raw)
        self.assertFalse(selection.explain(winger_only, slots["GK"])["eligible"])
        self.assertIsNone(selection.eligible_fit(winger_only, slots["GK"]))
        keeper = SimpleNamespace(positions={"GK": 20}, raw=raw)
        self.assertTrue(selection.eligible(keeper, slots["GK"]))
        self.assertFalse(selection.eligible(keeper, slots["ML"]))
        raw.update(Crossing=90, Dribbling=90, Technique=90, Teamwork=90,
                   Acceleration=90, Pace=90, Agility=90)
        self.assertAlmostEqual(selection.fit(winger_only, winger), (16*90 + 4*70)/20)
        raw['Eccentricity'] = 80
        self.assertAlmostEqual(selection.fit(keeper, slots["GK"]), (16*72.5 + 4*70 + 3*20)/23)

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
            self.assertEqual(manager.slot_fit(player, slot), weak_fit)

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

    def test_rejects_invalid_or_simultaneous_foot_rules(self):
        for rules in ({'preferred_foot': 'both'}, {'preferred_foot': False},
                      {'preferred_foot': 'left', 'required_foot': 'right'},
                      {'preferred_foot': 'left', 'required_foot': 'left'}):
            with self.subTest(rules=rules):
                doc = copy.deepcopy(self.doc)
                doc['slots'][1].update(rules)
                with self.assertRaisesRegex(ValueError, 'preferred_foot'):
                    tactic_config.validate(doc)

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
