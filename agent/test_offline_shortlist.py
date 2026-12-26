import csv
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from test_scouting import TODAY, player, rangers_shape
import fm_shortlist
import offline_players
import scouting
import server


class ArchivedShortlistTests(unittest.TestCase):
    def test_dated_file_pool_search_profile_csv_and_native_export(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            archive = offline_players.Archive(folder, 'test-career', 88, 'config:test')
            players = [player(i) for i in (1,2,3,4,4)]
            players[-1].address += 200
            players[1].ca = 111
            meta = dict(scope='test-career', club_uid=88, date=str(TODAY), stamp=12.5, count=len(players),
                        build='FM27', tactic={'analysis_shape':rangers_shape()})
            groups = dict(own=[players[3].address], clubs=None)
            archive._write(meta, groups, players)
            http = server.ThreadingHTTPServer(('127.0.0.1',0), server.Handler)
            thread = threading.Thread(target=http.serve_forever,daemon=True)
            thread.start()
            def request(path, query=None, data=None, as_csv=False):
                url = f'http://127.0.0.1:{http.server_port}/api/offline/'+path+'?'+urlencode(query or {})
                with urlopen(Request(url, data=data)) as response:
                    return list(csv.reader(io.StringIO(response.read().decode('utf-8-sig')))) if as_csv else json.load(response)

            try:
                with (patch.object(server, 'OFFLINE', archive), patch.object(server, 'ROSE', object()),
                      patch.object(server,'OFFLINE_SEARCH',scouting.SearchIndex()), patch.object(fm_shortlist,'shortlist_directory',return_value=folder)):
                    encoded = fm_shortlist.encode('Rangers trial', [1,2,2,4,4444])
                    pooled = request('players/import-shortlist', {'stamp':'12.5'}, encoded)
                    self.assertEqual([pooled[k] for k in ('count','duplicates','missing','ambiguous','date','scope')],
                                     [2,1,1,1,str(TODAY),'test-career'])
                    query = dict(stamp='12.5',pool=pooled['pool'],slot='STL',sort='ca',limit=1,offset=1)
                    page = request('players', query)
                    self.assertEqual((page['total'],page['rows'][0]['uid']), (2,2))
                    row = page['rows'][0]
                    self.assertEqual(request('player/key:'+row['key'], {'stamp':'12.5'})['uid'],2)
                    export = dict(query,snapshot=page['csv_snapshot'])
                    csv_rows = request('players/csv', dict(export,csv_columns='name,ca'), as_csv=True)
                    self.assertEqual(len(csv_rows),3)
                    result = request('players/shortlist', export, b'')
                    self.assertIn(str(TODAY),result['filename'])
                    self.assertIn(server.career.CLUB,result['filename'])
                    self.assertEqual(result['scope'],'test-career')
                    self.assertEqual(fm_shortlist.decode((folder/result['filename']).read_bytes())[1], [1,2])
                    narrowed = request('players/shortlist',dict(export,minca='120'),b'')
                    self.assertEqual(fm_shortlist.decode((folder/narrowed['filename']).read_bytes())[1],[1])
                    # Club selects only one of two records with a repeated UID. FMF cannot distinguish it.
                    with self.assertRaises(HTTPError):
                        request('players/shortlist',dict(stamp='12.5',snapshot='12.5',club_uid=88),b'')
                    for bad in (dict(export,snapshot='12.5'),dict(export,stamp='11.5')):
                        with self.assertRaises(HTTPError):
                            request('players/shortlist',bad,b'')
                    archive._write(dict(meta, stamp=13),groups,players)
                    with self.assertRaises(HTTPError):
                        request('players',dict(query,stamp='13'))
                    with self.assertRaises(HTTPError):
                        request('players/import-shortlist',{'stamp':'12.5'},encoded)
                    with self.assertRaises(HTTPError):
                        request('players/import-shortlist',{},encoded)
            finally:
                http.shutdown(); thread.join(); http.server_close()
