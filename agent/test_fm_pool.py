"""Regressions for importing the live Player Database across both player layouts."""
from pathlib import Path
from types import SimpleNamespace
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import fm_pool


class PlayerPoolTests(unittest.TestCase):
    def setUp(self):
        self.session, self.team, self.start = 0x11000, 0x22000, 0x33000
        self.vtable = struct.pack('<Q', 0x44000)
        self.players = [SimpleNamespace(address=0x50000 + i*0x1000, uid=42, person_shift=shift)
                        for i, shift in enumerate((0, 248))]
        self.memory = {self.session: self.vtable, self.session + 0x48: struct.pack('<Q', self.team)}
        self.rows = [0x60000, 0x60100, 0x60200]
        for row, p in zip(self.rows, self.players):
            person = p.address + 648 + p.person_shift
            self.memory[row] = struct.pack('<Q', person)
            self.memory[person + 12] = struct.pack('<I', p.uid)
        self.memory[self.rows[2]] = struct.pack('<Q', 0x70000)  # outside the retained population
        self.set_rows(self.rows)

    def set_rows(self, rows):
        end = self.start + 8*len(rows)
        self.memory[self.session + 16] = struct.pack('<3Q', self.start, end, end)
        self.memory[self.start] = struct.pack(f'<{len(rows)}Q', *rows)

    def load(self, *, uid_offset=None):
        return fm_pool.read_results(lambda a, n: self.memory.get(a, b'')[:n], self.session,
                                    self.vtable, self.team, self.players, uid_offset=uid_offset)

    def test_equal_uids_resolve_by_person_including_player_coach(self):
        self.assertEqual(self.load(), ({p.address for p in self.players}, 3))
        self.set_rows([])
        self.assertEqual(self.load(), (set(), 0))

    def test_2720_rows_resolve_by_uid_without_using_the_first_pointer(self):
        third = SimpleNamespace(address=0x72000, uid=43, person_shift=248)
        self.players.append(third)
        self.memory[third.address + 660 + third.person_shift] = struct.pack('<I', third.uid)
        for row, uid in zip(self.rows, (third.uid, 42, 999)):
            self.memory[row + 0x24] = struct.pack('<I', uid)

        # The row for UID 42 is ambiguous, and UID 999 is outside the scan.
        self.assertEqual(self.load(uid_offset=0x24), ({third.address}, 3))
        self.memory[third.address + 660 + third.person_shift] = struct.pack('<I', 99)
        with self.assertRaisesRegex(ValueError, 'save has changed'):
            self.load(uid_offset=0x24)

    def test_2720_reused_row_uid_during_import_is_rejected(self):
        row = self.rows[0]
        self.set_rows([row])
        identity = row + 0x24
        self.memory[identity] = struct.pack('<I', 42)

        def read(address, size):
            data = self.memory.get(address, b'')[:size]
            if address == identity:
                self.memory[identity] = struct.pack('<I', 43)
            return data

        with self.assertRaisesRegex(ValueError, 'changed the results'):
            fm_pool.read_results(read, self.session, self.vtable, self.team, self.players,
                                 uid_offset=0x24)

    def test_wrong_team_or_reused_person_cannot_publish_a_list(self):
        self.memory[self.players[0].address + 648 + 12] = struct.pack('<I', 99)
        with self.assertRaisesRegex(ValueError, 'save has changed'):
            self.load()
        self.memory[self.session + 0x48] = bytes(8)
        with self.assertRaisesRegex(ValueError, 'search changed'):
            self.load()

    def test_expired_pool_never_widens_to_the_full_database(self):
        pool = fm_pool.PlayerPool()
        pool.token, pool.snapshot = 'imported', 1
        self.assertEqual(pool.resolve('imported', 1), set())
        with self.assertRaises(ValueError):
            pool.resolve('imported', 2)

    def test_selects_initialized_search_alongside_spare_or_other_team(self):
        def header(team, *, completed=0, vector=0):
            data = bytearray(0x60)
            data[:8] = self.vtable
            struct.pack_into('<Q', data, 0x48, team)
            struct.pack_into('<I', data, 0x58, completed)
            struct.pack_into('<Q', data, 0x10, vector)
            return data

        headers = {1: header(self.team), 2: header(self.team, vector=self.start),
                   3: header(self.team + 1, completed=1)}
        def select():
            return fm_pool.select_session(lambda a, n: headers[a][:n], headers, self.vtable, self.team)

        self.assertEqual(select(), 2)
        headers[2] = header(self.team, completed=1)  # a completed, empty result
        self.assertEqual(select(), 2)
        headers[1] = header(self.team, vector=self.start)
        with self.assertRaisesRegex(ValueError, 'multiple recruitment searches'):
            select()

    def test_screen_kind_distinguishes_empty_and_dual_role_searches(self):
        def header(kind, active):
            data = bytearray(0x60)
            data[:8] = self.vtable
            struct.pack_into('<Q', data, 0x48, self.team)
            data[0x5c], data[0x5e] = kind, active
            return data
        headers = {1: header(1, 0), 2: header(2, 1)}
        read = lambda address, size: headers[address][:size]
        self.assertEqual(fm_pool.select_session(read, headers, self.vtable, self.team,
                                                screen='Staff Recruitment'), 2)
        with self.assertRaisesRegex(ValueError, 'Player Database'):
            fm_pool.select_session(read, headers, self.vtable, self.team, screen='Player Database')
        headers[2] = header(1, 1)
        with self.assertRaisesRegex(ValueError, 'Staff Recruitment'):
            fm_pool.select_session(read, headers, self.vtable, self.team, screen='Staff Recruitment')

    def test_visible_player_results_can_have_different_search_counters(self):
        header = bytearray(96)
        header[:8] = self.vtable
        struct.pack_into('<Q3I', header, 0x48, self.team, 156116, 0xffffffff, 156122)
        header[0x5c], header[0x5e] = 1, 1
        self.assertEqual(fm_pool.select_session(lambda a,n: header[:n], [self.session],
                         self.vtable, self.team, screen='Player Database'), self.session)

    def test_staff_session_with_buffers_alongside_counter_only_session(self):
        def header(counter, start=0):
            h = bytearray(96)
            h[:8] = self.vtable
            struct.pack_into('<3Q', h, 16, start, start, start)
            struct.pack_into('<Q3I', h, 72, self.team, counter, 0xffffffff, counter)
            h[92], h[94] = 2, 1
            return h

        headers = {1: header(69538), 2: header(69500, self.start)}
        def select():
            return fm_pool.select_session(lambda a, n: headers[a][:n], headers, self.vtable,
                                          self.team, screen='Staff Recruitment')

        self.assertEqual(select(), 2)
        headers[1] = header(69538, self.start + 1024)
        with self.assertRaisesRegex(ValueError, 'multiple recruitment searches'):
            select()
        del headers[2]
        headers[1] = header(69538)
        self.assertEqual(select(), 1)

    def test_reused_result_row_during_import_is_rejected(self):
        expected = self.memory[self.rows[0]]
        def read(address, size):
            value = self.memory.get(address, b'')[:size]
            if address == self.rows[0] and value == expected:
                self.memory[address] = self.memory[self.rows[1]]
            return value
        with self.assertRaisesRegex(ValueError, 'changed the results'):
            fm_pool.read_results(read, self.session, self.vtable, self.team, self.players)
