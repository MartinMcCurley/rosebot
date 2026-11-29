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
        self.rose = SimpleNamespace(build=SimpleNamespace(staff_person_vtables=self.tables),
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
