from contextlib import contextmanager
import datetime
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import fm_staff
import staff


class StaffImportTests(unittest.TestCase):
    def setUp(self):
        self.memory = bytearray(0x50000)
        self.persons = [0x30000, 0x31000]
        self.entries = [0x20000, 0x20100]
        self.session, self.start, self.team = 0x11000, 0x12000, 0x13000
        self.tables = (0x40000, 0x40100)
        self.rose = SimpleNamespace(build=SimpleNamespace(staff_person_vtables=self.tables,
                                                          staff_search_key_offset=None),
                                    today=lambda: datetime.date(2027, 6, 10), module_base=0,
                                    loaded_at=1, game_date=datetime.date(2027, 6, 10))
        for entry, person, table in zip(self.entries, self.persons, self.tables):
            struct.pack_into('<Q', self.memory, entry, person)
            struct.pack_into('<Q', self.memory, person, table)
            struct.pack_into('<I', self.memory, person + 12, 42)
            struct.pack_into('<HH', self.memory, person - 38, 95, 149)
            self.memory[person - 256 + 48] = 85
        self.set_rows(self.entries)
        self.pool = fm_staff.StaffPool()

    def set_rows(self, entries):
        end = self.start + len(entries) * 8
        struct.pack_into('<3Q', self.memory, self.session + 16, self.start, end, end)
        struct.pack_into(f'<{len(entries)}Q', self.memory, self.start, *entries)

    def load(self):
        @contextmanager
        def session(rose, team, screen):
            self.assertEqual(screen, 'Staff Recruitment')
            yield lambda a, n: bytes(self.memory[a:a+n]), self.session, b''
        with patch.object(fm_staff, 'search_session', session):
            return self.pool.load(self.rose, self.team)

    def test_club_coaching_roster_checks_live_contracts_and_handles_same_day_staff_changes(self):
        club, manager_person, foreign_team = 0x14000, 0x2d000, 0x15000
        build = self.rose.build
        build.roster_offsets, build.club_coaching_offset = (24, 56), 120
        build.player_staff_vtable = 0x42000
        build.manager_vtable = 0x43000
        struct.pack_into('<Q', self.memory, manager_person, build.manager_vtable)
        self.memory[manager_person - fm_staff.HUMAN_PERSON_IN_BLOCK + 0x14] = 17
        self.rose.read_at = lambda a, n: bytes(self.memory[a:a+n])
        def vector(address, start, pointers):
            end = start + len(pointers) * 8
            struct.pack_into('<3Q', self.memory, address, start, end, end)
            struct.pack_into(f'<{len(pointers)}Q', self.memory, start, *pointers)
        vector(club+24, 0x17100, [self.team])
        blocks = [p-fm_staff.PERSON_IN_BLOCK for p in self.persons]
        vector(club+120, 0x17200, blocks)
        struct.pack_into('<Q', self.memory, self.team+48, club)
        for i, person in enumerate([*self.persons, manager_person]):
            contract = 0x23000 + 0x100 * i
            struct.pack_into('<I', self.memory, person+12, i+1)
            struct.pack_into('<Q', self.memory, person+168, contract)
            struct.pack_into('<2Q', self.memory, contract+8, person, self.team)
            self.memory[contract+38] = 34
        me = {'addr':hex(manager_person), 'name':'Human'}
        with patch.object(engine.builds, 'read_game_date', return_value=self.rose.game_date):
            load = lambda: fm_staff.club_staff_roster(self.rose, self.team, me)
            self.assertEqual({r['id'] for r in load()['rows']}, {'1','2','3'})
            struct.pack_into('<Q', self.memory, 0x23000+16, foreign_team)
            self.assertEqual({r['id'] for r in load()['rows']}, {'2','3'})
            vector(club+120, 0x17200, [])
            self.assertEqual([r['name'] for r in load()['rows']], ['Human'])
            build.club_directory_offsets = (96, 144, 272, 328)
            vector(club+96, 0x17300, blocks)  # Includes a stale foreign contract.
            vector(club+144, 0x17400, [blocks[1]])
            struct.pack_into('<Q', self.memory, club+328, blocks[1])
            all_staff = fm_staff.club_staff_roster(self.rose, self.team, me, all_departments=True)
            self.assertEqual([r['id'] for r in all_staff['rows']], ['2','3'])
            self.assertEqual(all_staff['rows'][-1]['attributes']['Authority'], 17)
            self.assertTrue(all_staff['source']['live'])

    def test_authority_scale_and_squad_specific_contract(self):
        read = lambda a, n: bytes(self.memory[a:a+n])
        person = self.persons[0]
        contract, club = 0x23000, 0x14000
        self.memory[person-256+0x14] = 18
        struct.pack_into('<Q', self.memory, person+168, contract)
        struct.pack_into('<Q', self.memory, contract+16, self.team)
        struct.pack_into('<Q', self.memory, self.team+48, club)
        self.memory[contract+38] = 20
        for kind, age, expected in [(0,100,'First team'), (0x10A,21,'U21'), (0x10B,19,'U19'),
                                    (0x10C,18,'U18'), (0x10A,18,None), (99,19,None)]:
            struct.pack_into('<IB', self.memory, self.team+0x28, kind, age)
            row = fm_staff.staff_row(read, person, self.tables, self.rose.game_date)
            self.assertEqual((row['job'], row['squad'], row['attributes']['Authority']),
                             ('Assistant manager', expected, 18))
        self.memory[person-256+0x14] = 21
        self.assertIsNone(fm_staff.staff_row(read, person, self.tables, self.rose.game_date)['attributes']['Authority'])

    def test_staff_and_player_coach_with_shared_uid_and_no_external_export(self):
        result = self.load()
        self.assertEqual((result['count'], result['total']), (2, 2))
        data = self.pool.resolve(result['pool'], 1)
        with patch.object(staff, 'snapshot', side_effect=AssertionError):
            view = staff.query({'club': ['*'], 'filters': ['{"attr:Physiotherapy":{"min":17}}']},
                               self.rose, data)
        self.assertTrue(view['source']['live'])
        self.assertEqual(view['total'], 2)
        self.assertEqual((view['rows'][0]['ca'], view['rows'][0]['pa']), (95, 149))

    def test_foreign_row_preserves_previous_import_and_empty_replaces_it(self):
        original = self.load()['pool']
        self.assertEqual(self.load()['pool'], original)
        struct.pack_into('<Q', self.memory, self.persons[0], 0x40500)
        with self.assertRaisesRegex(ValueError, 'staff record'):
            self.load()
        self.assertEqual(len(self.pool.resolve(original, 1)['rows']), 2)
        self.set_rows([])
        empty = self.load()
        self.assertEqual(empty['count'], 0)
        self.assertEqual(self.pool.resolve(empty['pool'], 1)['rows'], [])
        for token, snapshot in [(original, 1), (empty['pool'], 2)]:
            with self.assertRaisesRegex(ValueError, 'staff list has changed'):
                self.pool.resolve(token, snapshot)

    def test_2720_uses_database_index_and_uid_and_preserves_pool_on_failed_match(self):
        self.rose.build.staff_search_key_offset = engine.builds.FM27_2720.staff_search_key_offset
        self.rose.pid = 1
        # The leading pointer refers to display data. Even a shared UID can
        # be resolved by the database index stored alongside it.
        for index, (entry, person) in enumerate(zip(self.entries, self.persons), 7):
            struct.pack_into('<Q', self.memory, entry, 0x25000)
            for address in (entry + 0x20, person + 8):
                struct.pack_into('<II', self.memory, address, index, 42)
        self.rose._sweep = engine.Rose._sweep.__get__(self.rose)
        self.rose._regions = lambda handle: [(0x2f000, 0x3000)]
        self.rose._read = lambda handle, address, size: bytes(self.memory[address:address+size])
        with patch.object(engine.k32, 'OpenProcess', return_value=1), patch.object(engine.k32, 'CloseHandle'):
            original = self.load()
            self.assertEqual((original['count'], original['total']), (2, 2))
            struct.pack_into('<II', self.memory, self.entries[0] + 0x20, 9, 42)
            with self.assertRaisesRegex(ValueError, 'could not be matched'):
                self.load()
            struct.pack_into('<II', self.memory, self.entries[0] + 0x20, 8, 42)
            struct.pack_into('<II', self.memory, self.persons[0] + 8, 8, 42)
            with self.assertRaisesRegex(ValueError, 'Two FM staff records'):
                self.load()
            self.assertEqual(len(self.pool.resolve(original['pool'], 1)['rows']), 2)
