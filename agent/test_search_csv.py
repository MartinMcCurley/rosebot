"""CSV searches use the visible schema and the same population as the table."""
import csv
import io
import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from test_scouting import TODAY, player, rangers_shape, scouting, selection
import search_csv
import server


class SearchCsvTests(unittest.TestCase):
    def test_full_role_search_and_shortfalls_use_visible_order(self):
        reference, clone, weaker, filtered = [player(i, positions={'DM':20}) for i in range(1,5)]
        clone.first_name = '=FORMULA'
        clone.club = '  @example,"quoted"'
        clone.wage = 0
        weaker.raw['Passing'] = 60
        weaker.attributes['Passing'] = 12
        weaker.wage = None
        filtered.attributes['Passing'] = 3
        fields = ['name','club','role_name','role_gain','Passing','wage','potential_role_meta','world']
        q = {'slot':'DMR','replace':selection.player_key(reference),'sort':'role_gain','limit':'1','offset':'1',
             'then_sort':json.dumps([{'field':'name','direction':'desc'}]),
             'conditions':json.dumps({'mode':'all','groups':[{'mode':'all','rules':[{'field':'Passing','min':10}]}]})}
        body = scouting.search([reference,clone,weaker,filtered], TODAY, q, shape=rangers_shape(), csv_columns=fields)
        self.assertTrue(body.startswith(b'\xef\xbb\xbf'))
        rows = list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
        self.assertEqual(rows[0], ['Player','Club','Role','Role gain vs reference','Passing','Wage / week','Potential Role Meta','Position world rank'])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][:6], ["'=FORMULA 2", "'  @example,\"quoted\"", 'DLP','0.0','15','0'])
        self.assertLess(float(rows[2][3]), 0)
        self.assertEqual(rows[2][5], '')
        self.assertTrue(rows[1][6] and rows[1][7])

    def test_schema_and_safe_values(self):
        self.assertEqual(search_csv.literal(0), 0)
        self.assertEqual(search_csv.literal(-4.5), -4.5)
        self.assertEqual(search_csv.literal('Unknown'), 'Unknown')
        for unsafe in ['=A1',' +1',' \t@link','\rfield','－text']:
            self.assertTrue(search_csv.literal(unsafe).startswith("'"))
        for schema in ['','name,name','actions,name','club','name,' + ','.join(scouting.ATTRIBUTES[:13])]:
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                search_csv.columns({'csv_columns':schema}, scouting.ATTRIBUTES)

    def test_http_export_checks_snapshot_and_ignores_page(self):
        rose = scouting.engine.Rose()
        rose.players = [player(i) for i in range(1, 204)]
        rose.game_date, rose.loaded_at = TODAY, 1234
        http = server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        params = {'limit':'2','offset':'100','sort':'ca','then_sort':'[{"field":"name","direction":"asc"}]',
                  'csv_columns':'name,ca','snapshot':'1234'}
        with patch.object(server,'ROSE',rose), patch.object(server,'SCOUTING',scouting.SearchIndex()):
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            base=f'http://127.0.0.1:{http.server_port}/api/players/csv?'
            try:
                with urlopen(base+urlencode(params)) as response:
                    self.assertEqual(response.headers.get_content_type(),'text/csv')
                    rows=list(csv.reader(io.StringIO(response.read().decode('utf-8-sig'))))
                self.assertEqual(len(rows),204)
                self.assertEqual(rows[1:4], [['Player 1','120'],['Player 10','120'],['Player 100','120']])
                with self.assertRaises(HTTPError):
                    urlopen(base+urlencode(dict(params,snapshot='different')))
            finally:
                http.shutdown(); thread.join(); http.server_close()
