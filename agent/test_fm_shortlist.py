"""Read the FMF manifest and player record independently of the exporter."""
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from types import SimpleNamespace

import zstandard
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import fm_shortlist
import fm_pool
import staff


class ShortlistTests(unittest.TestCase):
    def test_archive_contents_and_repeat_export(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            ids = [2000123456, 3141592653, 2000123456, 0xffffffff]
            first = fm_shortlist.save(ids, '2027-01-03', directory)
            blob = (directory / first['filename']).read_bytes()
            second = fm_shortlist.save(ids, '2027-01-03', directory)
            self.assertNotEqual(first['filename'], second['filename'])
            self.assertEqual((directory / first['filename']).read_bytes(), blob)
            self.assertEqual((first['count'], first['matches'], first['duplicates'], first['missing']),
                             (2, 4, 1, 1))

        decompress = zstandard.ZstdDecompressor().decompress
        self.assertEqual(blob[:9], bytes.fromhex('02016166652e080000'))
        end, start, count = struct.unpack_from('<QQB', blob, 9)
        self.assertEqual(count, 3)
        self.assertEqual(blob[end+9:end+18], bytes.fromhex('0201666d662e080000'))
        index = io.BytesIO(decompress(blob[end+18:]))

        def integer(stream):
            return struct.unpack('<I', stream.read(4))[0]

        def string(stream):
            return stream.read(integer(stream)).decode('utf-8')

        files = {}
        def read_directory(prefix):
            for _ in range(integer(index)):
                path = prefix + string(index) + string(index)
                offset, size, raw = struct.unpack('<QQQ', index.read(24))
                index.read(16)
                block = blob[9+start+offset:9+start+offset+size]
                self.assertEqual(struct.unpack_from('<II', block), (16, 16))
                cipher = Cipher(algorithms.AES(block[8:24]), modes.CTR(block[24:40])).decryptor()
                files[path] = decompress(cipher.update(block[40:]) + cipher.finalize())
                self.assertEqual(len(files[path]), raw)
            for _ in range(integer(index)):
                read_directory(prefix + string(index) + '/')

        name = string(index)
        read_directory('')
        self.assertEqual(index.read(), b'')
        self.assertEqual(set(files), {'image.img', name + '.slf', '_data/details.aom'})
        details = io.BytesIO(files['_data/details.aom'])
        details.seek(8)
        self.assertEqual((string(details), string(details)), ('PLAYER_SHORTLIST_TYPE_HANDLER', name))
        players = io.BytesIO(files[name + '.slf'])
        players.seek(13)
        self.assertEqual((string(players), integer(players)), (name, 2))
        self.assertEqual([integer(players), integer(players)], ids[:2])
        self.assertEqual(players.read(), b'\0')

    def test_import_and_snapshot_bound_pool(self):
        name, uids = fm_shortlist.decode(fm_shortlist.encode('Candidates', [7, 7, 9, 12, 0xffffffff]))
        self.assertEqual(name, 'Candidates')
        rose = SimpleNamespace(loaded_at=9, players=[
            SimpleNamespace(uid=7, address=101), SimpleNamespace(uid=9,address=201), SimpleNamespace(uid=9,address=202)])
        pool = fm_pool.PlayerPool()
        result = pool.import_uids(rose,name,uids)
        self.assertEqual((result['count'],result['duplicates'],result['ambiguous'],result['missing']),(1,1,1,2))
        self.assertEqual(pool.resolve(result['pool'],9),{101})
        with self.assertRaises(ValueError):
            pool.resolve(result['pool'],10)
        example = fm_shortlist.encode('Example', [4])
        for invalid in (b'', example[:20], b'X'+example[1:],example[:50]+example[-20:]):
            with self.subTest(blob=len(invalid)), self.assertRaises(ValueError):
                fm_shortlist.decode(invalid)

    def test_club_staff_shortlist_follows_current_contracts_in_same_save(self):
        files = staff.ShortlistFiles()
        data = {'club_source_key': (1, 10, 42), 'rows': [{'id':'1'}, {'id':'2'}]}
        token = files.load(data, [1, 2])['file']
        refreshed = dict(data, rows=[{'id':'2', 'job':'Coach'}, {'id':'3'}])
        self.assertEqual(files.resolve(token, refreshed)['rows'], [{'id':'2', 'job':'Coach'}])
        with self.assertRaisesRegex(ValueError, 'source changed'):
            files.resolve(token, dict(refreshed, club_source_key=(2, 20, 42)))

    def test_staff_file_type_and_identity_coverage(self):
        blob=fm_shortlist.encode('Backroom',[4,8,9,10],staff=True)
        with self.assertRaisesRegex(ValueError,'player shortlist'):
            fm_shortlist.decode(blob)
        _,ids=fm_shortlist.decode(blob,staff=True)
        data={'rows':[{'id':k} for k in ('4','8','8','10')],'source':{'date':'2027-01-04'}}
        files=staff.ShortlistFiles()
        result=files.load(data,ids)
        self.assertEqual((result['count'],result['ambiguous'],result['missing']),(2,1,1))
        self.assertEqual([r['id'] for r in files.resolve(result['file'],data)['rows']],['4','10'])
        with self.assertRaisesRegex(ValueError,'source changed'):
            files.resolve(result['file'],dict(data))

    def test_invalid_or_empty_selection_creates_no_file(self):
        with tempfile.TemporaryDirectory() as folder:
            for ids in ([], [0], [-1], [2**32]):
                with self.subTest(ids=ids), self.assertRaises(ValueError):
                    fm_shortlist.save(ids, '2027-01-03', Path(folder))
            self.assertEqual(list(Path(folder).iterdir()), [])
