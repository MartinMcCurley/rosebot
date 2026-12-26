import csv
import io
import json
import unittest
from unittest.mock import patch

from test_scouting import TODAY, player, scouting
import engine


class ScoutingDetailTests(unittest.TestCase):
    def test_foot_uses_raw_observations_and_filter_handles_equal_and_missing(self):
        players = [player(i) for i in range(1, 5)]
        for p, left, right in zip(players, (95,95,94,0), (95,94,95,90)):
            p.raw.update(LeftFoot=left, RightFoot=right)
        rows = scouting.search(players, TODAY, {'sort':'stronger_foot', 'direction':'asc'})['rows']
        self.assertEqual([p['stronger_foot'] for p in rows], ['Equal','Left','Right',None])
        self.assertEqual(scouting.search(players, TODAY, {'stronger_foot':'Left'}, shortlist=True), [2])

    def test_height_reputations_loans_nationality_groups_and_csv(self):
        players = [player(1, height_cm=181, reputation_current=7200, reputation_home=8000,
                          reputation_world=4123, nationality_code='SCO'),
                   player(2, height_cm=65535, reputation_current=65535, reputation_home=0,
                          reputation_world=65535), player(3, height_cm=180)]
        query = dict(nationality_code='sco', minheight='181', maxheight='181',
                     minreputation_home='8000', maxreputation_world='4123', loan_status='Loaned in',
                     conditions=json.dumps({'mode':'all','groups':[{'mode':'all','rules':[
                         {'field':'height_cm','max':181},{'field':'reputation_current','min':7200}]}]}))
        loans = {players[0].address:'in', players[2].address:'out'}
        columns = ['name','height_cm','reputation_current','reputation_home','reputation_world',
                   'stronger_foot','nationality_code','loan_status']
        data = scouting.search(players,TODAY,query,csv_columns=columns,loans=loans)
        header, row = csv.reader(io.StringIO(data.decode('utf-8-sig')))
        self.assertEqual(row[1:], ['181','7200','8000','4123','Equal','SCO','Loaned in'])
        self.assertEqual(header[-2:], ['Primary nationality','Managed-club loan'])
        queried = scouting.search(players,TODAY,{'sort':'height_cm','direction':'asc'},loans=loans)['rows']
        self.assertEqual([p['uid'] for p in queried], [3,1,2])
        self.assertTrue(all(queried[-1][k] is None for k in ('height_cm','loan_status',*scouting.REPUTATIONS)))
        with self.assertRaisesRegex(ValueError, 'no verified'):
            scouting.search(players,TODAY,query)
        self.assertEqual(scouting.search(players,TODAY,query,loans={})['total'],0)

    def test_primary_country_code_uses_one_lookup_per_nation_including_free_agents(self):
        rose = engine.Rose()
        nation = 0x21000000000
        players = [player(i, nation_addr=n, team_addr=0) for i,n in enumerate((nation,nation,nation+256,0))]
        with patch.object(engine.fm26, 'read_text', side_effect=['ENG','INVALID']) as read:
            rose._read_clubs(None, players)
        self.assertEqual([p.nationality_code for p in players], ['ENG','ENG',None,None])
        self.assertEqual(read.call_count,2)
