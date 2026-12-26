import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.request import urlopen

from test_scouting import TODAY, player, rangers_shape, scouting
import performance_pool


class PerformancePoolTests(unittest.TestCase):
    def setUp(self):
        self.slot = next(slot for slot in rangers_shape() if slot[0] == 'STL')
        self.players = [player(1), player(2), player(3, positions={'DC':20}), player(4)]
        self.reader = SimpleNamespace(players=self.players, today=lambda:TODAY, loaded_at='sample')
        self.members = {p.address for p in self.players[:3]}

    def test_only_reads_eligible_members_and_preserves_measured_zero(self):
        self.players[-1].raw = dict.fromkeys(self.players[-1].raw,100)
        key = scouting.selection.player_key(self.players[1])
        report = {'available':True, 'game_date':str(TODAY), 'players': {
            key:{'minutes':555,'metrics':{'key_passes_p90':0.0}}}}
        read = Mock(return_value=report)
        result = performance_pool.build(self.reader, self.members, self.slot, 'FM list', read)
        self.assertEqual(read.call_args.args[0], self.players[:2])
        self.assertEqual((result['members'],result['eligible'], result['date']), (3,2,str(TODAY)))
        row, = result['rows']
        self.assertEqual((row['minutes'],row['key'],row['metrics']), (555,key,{'key_passes_p90':0.0}))
        self.assertEqual(row['rating'], scouting.world.for_rose(self.reader).eligible_slot_score(self.players[1],self.slot))
        self.assertLess(row['rating'],99)  # The best player is outside the requested cohort.

    def test_no_matching_date_and_cap_never_reads_all_world_stats(self):
        reported = Mock(return_value={'available':True,'game_date':'2099-03-10','players':{}})
        self.assertFalse(performance_pool.build(self.reader,self.members,self.slot,'FM list',reported)['available'])
        self.reader.players = [player(i) for i in range(performance_pool.MAX_ELIGIBLE+1)]
        read = Mock()
        with self.assertRaisesRegex(ValueError, '500'):
            performance_pool.build(self.reader,{p.address for p in self.reader.players},self.slot,'FM list',read)
        read.assert_not_called()

    def test_archived_route_never_uses_a_live_stats_reader(self):
        import server
        self.reader.meta = {'tactic':{'analysis_shape':[self.slot]}}
        self.reader.member_addresses = Mock(return_value=self.members)
        key = scouting.selection.player_key(self.players[0])
        self.reader.role_performance = {'available':True,'game_date':str(TODAY),'players':{
            key:{'minutes':900,'metrics':{'key_passes_p90':2.3}}}}
        with patch.object(server.OFFLINE,'read',return_value=self.reader) as archive, \
                patch.object(server.role_live_stats,'report',side_effect=AssertionError('live reader called')):
            with server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as http:
                thread = threading.Thread(target=http.serve_forever,daemon=True)
                thread.start()
                try:
                    path = f'http://127.0.0.1:{http.server_port}/api/offline/players/performance-pool?slot=STL&stamp=test'
                    with urlopen(path) as response:
                        result = json.load(response)
                    self.assertEqual(result['rows'][0]['metrics'],{'key_passes_p90':2.3})
                    archive.assert_called_once_with('test')
                finally:
                    http.shutdown()
                    thread.join()


if __name__ == '__main__':
    unittest.main()
