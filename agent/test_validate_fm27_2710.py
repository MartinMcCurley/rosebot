"""Fail-closed checks for the isolated patch diagnostic; no live game needed."""
import copy
import datetime as dt
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_fm27_2710 as validation


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.date = dt.date(2026, 10, 10)
        self.report = {
            'fingerprint': [hex(v) for v in validation.FINGERPRINT],
            'versions': ['27.1.0+2505117'],
            'classes': {name: [{'rva': hex(rva), 'offset': offset}]
                        for name, (rva, offset) in validation.TABLES.items()},
            'expected_date': str(self.date),
            # Synthetic addresses are fixtures, not observed game clock RVAs.
            'clock_candidates': [{'rva': '0x1000', 'writable': True, 'executable': False},
                                 {'rva': '0x2000', 'writable': False, 'executable': True}],
        }

    def test_unique_data_candidate_is_isolated_from_production_profiles(self):
        before = dict(validation.builds.FINGERPRINT_PROFILES)
        candidate = validation.candidate_from_probe(self.report, self.date)
        self.assertEqual(candidate.clock_rva, 0x1000)
        self.assertEqual(candidate.player_vtable, 0x4e893d8)
        self.assertEqual(validation.builds.FINGERPRINT_PROFILES, before)
        self.assertIn('validation only', candidate.name)

    def test_wrong_build_version_date_and_subobject_are_rejected(self):
        for kind in ('fingerprint', 'version', 'date', 'rtti'):
            report = copy.deepcopy(self.report)
            with self.subTest(kind=kind):
                if kind == 'fingerprint':
                    report['fingerprint'][0] = '0x1'
                elif kind == 'version':
                    report['versions'] = ['27.0.1+2503222']
                elif kind == 'date':
                    report['expected_date'] = '2026-10-11'
                else:
                    report['classes']['.?AVHUMAN_NON_PLAYER@db@@'][0]['offset'] = 1128
                with self.assertRaises(ValueError):
                    validation.candidate_from_probe(report, self.date)

    def test_ambiguous_missing_and_executable_clocks_are_rejected(self):
        for candidates in (
            [],
            [{'rva': '0x1000', 'writable': True, 'executable': True}],
            [{'rva': '0x1000'}],
            [{'rva': '0x1000', 'writable': True, 'executable': False},
             {'rva': '0x2000', 'writable': True, 'executable': False}],
        ):
            with self.subTest(candidates=candidates):
                self.report['clock_candidates'] = candidates
                with self.assertRaises(ValueError):
                    validation.candidate_from_probe(self.report, self.date)


if __name__ == '__main__':
    unittest.main()
