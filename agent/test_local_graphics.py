from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.request import urlopen
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'RoseAI/ui'))
import local_graphics as art


def png(width=1):
    def chunk(kind, body):
        return struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body))
    return (art.PNG + chunk(b'IHDR',struct.pack('>IIBBBBB',width,1,8,0,0,0,0))
            + chunk(b'IDAT',zlib.compress(b'\0'+bytes(width))) + art.IEND)


class GraphicsTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/'graphics'
        self.pack=art.Graphics(self.root)

    def write(self,name,contents):
        file=self.root/name
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(contents)
        return file

    def test_numeric_portrait_composed_only_for_unambiguous_observed_player(self):
        reader=SimpleNamespace(players=[SimpleNamespace(uid=18104192)])
        self.assertIsNone(self.pack.portrait_uid(reader,18104192))
        self.write('iconfaces/18104192.png',png())
        self.assertEqual(self.pack.portrait_uid(reader,18104192),18104192)
        self.assertEqual(self.pack.image('player',18104192),png())
        reader.players *= 2
        self.assertIsNone(self.pack.portrait_uid(reader,18104192))
        self.assertIsNone(self.pack.image('player',0xffffffff))

    def test_club_types_limits_and_broken_or_unrelated_files(self):
        self.write('Logos TCM26/Europe/Scotland/Competitions/normal/1570.png',png(2))
        self.write('Logos TCM26/Europe/Scotland/Clubs/normal/1570_club.png',png())
        self.write('Logos TCM26/Europe/Scotland/Competitions/normal/1569.png',png())
        self.assertEqual(self.pack.club_ids([{'uid':1570},{'uid':1569}]),[1570])
        self.assertEqual(self.pack.image('club',1570),png())
        self.assertIsNone(self.pack.image('club',1569))
        for body in (b'text',png(2049),png()[:-15]+b'bad'+art.IEND,art.PNG+b'x'*art.MAX_BYTES):
            self.write('faces/1570.png',body)
            self.assertIsNone(self.pack.image('player',1570))
        self.assertIsNone(art._png(self.root/'iconfaces',self.root/'faces'/'1570.png'))

    def test_http_image_routes_and_absent_or_invalid_uids(self):
        import server
        self.write('logos/clubs/normal/1570.png',png())
        with patch.object(server.local_graphics,'installed',return_value=self.pack):
            with server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as http:
                thread=threading.Thread(target=http.serve_forever,daemon=True)
                thread.start()
                try:
                    base=f'http://127.0.0.1:{http.server_port}/api/art/'
                    with urlopen(base+'club/1570') as r:
                        self.assertEqual(r.headers['Content-Type'],'image/png')
                        self.assertEqual(r.read(),png())
                    for path in ('club/0001570','player/18104192','club/4294967295',
                                 'club/1570.png','club/%2e%2e%2f1570','file/1570'):
                        with urlopen(base+path) as r:
                            self.assertEqual(r.status,204)
                            self.assertEqual(r.read(),b'')
                finally:
                    http.shutdown()
                    thread.join()
