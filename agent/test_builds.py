"""Build identification and refusal tests; no running game required."""
from pathlib import Path
import struct
import sys
import unittest
from types import SimpleNamespace
import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoseAI/src/rose_scanner"))
import builds


def image(build, base=0x7ff000000000):
    memory = {}
    header = bytearray(4096)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 128)
    header[128:132] = b"PE\0\0"
    struct.pack_into("<H", header, 152, 0x20b)
    stamp, size = next((fp for fp, profile in builds.FINGERPRINT_PROFILES.items()
                        if profile == build), (1, 0x20000000))
    struct.pack_into("<I", header, 136, stamp)
    struct.pack_into("<I", header, 208, size)
    memory[base] = bytes(header)
    for index, (rva, name, displacement) in enumerate((
        (build.player_vtable, b".?AVACTUAL_PLAYER@db@@", 0),
        (build.manager_vtable, b".?AVHUMAN_NON_PLAYER@db@@", 1088),
        (build.tactics_vtable, b".?AVTACTICS_CREATOR_ARRAY@simatch@@", 0),
    )):
        col, td = 0x10000 + index * 256, 0x20000 + index * 256
        memory[base + rva - 8] = struct.pack("<Q", base + col)
        memory[base + col] = struct.pack("<6I", 1, displacement, 0, td, 0, col)
        memory[base + td + 16] = name + b"\0"
    return memory, lambda address, count: memory.get(address, b"")[:count]


class BuildTests(unittest.TestCase):
    def test_live_clock_masks_time_bits_and_tracks_day_changes(self):
        for day, time_bits, expected in ((182, 14, "2026-07-01"),
                                         (184, 9, "2026-07-03")):
            raw = (2026 << 16) | (time_bits << 9) | day
            reads = []
            def read(a, n):
                reads.append((a, n))
                return struct.pack("<I", raw)
            self.assertEqual(str(builds.read_game_date(read, 0x180000000,
                                                       builds.FM27)), expected)
            self.assertEqual(reads, [(0x180000000 + builds.FM27.clock_rva, 4)])

    def test_invalid_clock_fails_instead_of_using_a_stale_estimate(self):
        for data in (b"", b"\x00" * 4, struct.pack("<I", (2026 << 16) | 366),
                     struct.pack("<I", (2026 << 16) | 511)):
            with self.assertRaises(builds.UnsupportedBuild):
                builds.read_game_date(lambda a, n: data, 0, builds.FM27)
        self.assertIsNone(builds.read_game_date(lambda a, n: b"", 0, builds.FM26))

    def test_all_profiles_and_aslr(self):
        for profile in (builds.FM26, *builds.FINGERPRINT_PROFILES.values()):
            for base in (0x180000000, 0x7ff000000000):
                _, read = image(profile, base)
                self.assertEqual(builds.detect_build(read, base), profile)

    def test_unknown_fm27_fingerprint_rejected(self):
        memory, read = image(builds.FM27)
        header = bytearray(memory[0x7ff000000000])
        struct.pack_into("<I", header, 136, 42)
        memory[0x7ff000000000] = bytes(header)
        with self.assertRaises(builds.UnsupportedBuild):
            builds.detect_build(read, 0x7ff000000000)

    def test_patch_requires_its_own_fingerprint_and_rtti(self):
        base = 0x7ff000000000
        memory, read = image(builds.FM27_2701, base)
        memory[base + builds.FM27_2701.player_vtable - 8] = b''
        with self.assertRaises(builds.UnsupportedBuild):
            builds.detect_build(read, base)
        memory, read = image(builds.FM27_2701, base)
        header = bytearray(memory[base])
        struct.pack_into('<I', header, 136, 42)
        memory[base] = bytes(header)
        with self.assertRaises(builds.UnsupportedBuild):
            builds.detect_build(read, base)

    def test_patch_clock_uses_new_address_and_calendar_encoding(self):
        base = 0x180000000
        for day, expected in ((250, '2026-09-07'), (251, '2026-09-08')):
            raw = (2026 << 16) | (13 << 9) | day
            def read(address, count):
                self.assertEqual((address, count), (base + 0x57ca3b8, 4))
                return struct.pack('<I', raw)
            self.assertEqual(str(builds.read_game_date(read, base, builds.FM27_2701)), expected)

    def test_november_repack_still_requires_exact_fingerprint_and_rtti(self):
        base = 0x7ff000000000
        profile = builds.FM27_2503222
        for kind in ('stamp', 'size', 'rtti'):
            with self.subTest(kind=kind):
                memory, read = image(profile, base)
                if kind == 'rtti':
                    memory[base + profile.manager_vtable - 8] = b''
                else:
                    header = bytearray(memory[base])
                    struct.pack_into('<I', header, 136 if kind == 'stamp' else 208, 42)
                    memory[base] = bytes(header)
                with self.assertRaises(builds.UnsupportedBuild):
                    builds.detect_build(read, base)

    def test_november_repack_live_clock(self):
        base = 0x180000000
        def read(address, count):
            self.assertEqual((address, count), (base + 0x57ca3b8, 4))
            return struct.pack('<I', 0x07ea5906)
        self.assertEqual(str(builds.read_game_date(read, base, builds.FM27_2503222)),
                         '2026-09-19')

    def test_wrong_subobject_and_unreadable_module_rejected(self):
        memory, read = image(builds.FM27)
        col = 0x7ff000000000 + 0x10100
        data = bytearray(memory[col])
        struct.pack_into("<I", data, 4, 1128)
        memory[col] = bytes(data)
        with self.assertRaises(builds.UnsupportedBuild):
            builds.detect_build(read, 0x7ff000000000)
        with self.assertRaises(builds.UnsupportedBuild):
            builds.detect_build(lambda a, n: b"", 0)

    def test_2710_requires_exact_fingerprint_and_all_rtti_tables(self):
        base = 0x7ff000000000
        profile = builds.FM27_2710
        self.assertTrue(profile.experimental)
        for kind in ('stamp', 'size', 'player_vtable', 'manager_vtable', 'tactics_vtable'):
            with self.subTest(kind=kind):
                memory, read = image(profile, base)
                if kind.endswith('_vtable'):
                    memory[base + getattr(profile, kind) - 8] = b''
                else:
                    header = bytearray(memory[base])
                    struct.pack_into('<I', header, 136 if kind == 'stamp' else 208, 42)
                    memory[base] = bytes(header)
                with self.assertRaises(builds.UnsupportedBuild):
                    builds.detect_build(read, base)

    def test_2710_observed_clock_and_synthetic_next_day(self):
        base = 0x180000000
        # First word is observed in the desktop probe; next day is synthetic.
        for raw, expected in ((0x07ea4b1b, '2026-10-10'), (0x07ea4b1c, '2026-10-11')):
            def read(address, count):
                self.assertEqual((address, count), (base + 0x58268e0, 4))
                return struct.pack('<I', raw)
            self.assertEqual(str(builds.read_game_date(read, base, builds.FM27_2710)), expected)

    def test_shifted_player_layout_rejected(self):
        valid = SimpleNamespace(ca=120, pa=150, dob=datetime.date(2000, 1, 1),
                                positions={"ST": 20}, raw={"Pace": 75})
        builds.validate_players([valid])
        valid.ca = 40000
        with self.assertRaises(builds.UnsupportedBuild):
            builds.validate_players([valid])
        with self.assertRaises(builds.UnsupportedBuild):
            builds.validate_players([])


if __name__ == "__main__":
    unittest.main()
