"""Grouped search rules use the same displayed values and result set as Player Search."""
import json
import unittest

from test_scouting import TODAY, player, scouting
import scout_conditions


def group(mode, rules, **options):
    return dict(mode=mode, rules=rules, **options)


def encoded(mode, *groups):
    return json.dumps({'mode': mode, 'groups': groups})


class GroupedSearchTests(unittest.TestCase):
    def setUp(self):
        self.players = []
        for uid, level, strength, fee in ((1, 16, 7, 0), (2, 14, 14, 1000), (3, 13, 14, 1000)):
            p = player(uid, value=fee)
            p.attributes.update(Technique=level, FirstTouch=level, Strength=strength)
            p.raw.update(Technique=5*level, FirstTouch=5*level, Strength=5*strength)
            self.players.append(p)

    def results(self, conditions, **query):
        return scouting.search(self.players, TODAY, dict(sort='name', direction='asc',
                                     conditions=conditions, **query))

    def test_at_least_known_values_and_pool_intersect(self):
        keys = ['Finishing','OffTheBall','FirstTouch','Technique','Strength','Composure']
        rules = [dict(field=k, min=14) for k in keys]
        conditions = encoded('all', group('at_least', rules, count=5))
        self.assertEqual([p['uid'] for p in self.results(conditions)['rows']], [1, 2])
        self.players[0].raw['Technique'] = 0  # displayed cache alone is insufficient
        self.assertEqual([p['uid'] for p in self.results(conditions)['rows']], [2])
        self.assertEqual(self.results(conditions, maxvalue='999')['total'], 0)
        self.assertEqual(scouting.search(self.players, TODAY, {'conditions':conditions},
                                        pool={self.players[1].address}, shortlist=True), [2])

    def test_all_any_and_ranges_apply_before_pagination(self):
        strong = group('all', [{'field':'Strength','min':14}, {'field':'Technique','min':14}])
        technical_or_free = group('any', [{'field':'Technique','min':16}, {'field':'value','max':0}])
        self.assertEqual(self.results(encoded('all', strong, technical_or_free))['total'], 0)
        page = self.results(encoded('any', strong, technical_or_free), limit='1', offset='1')
        self.assertEqual((page['total'], page['rows'][0]['uid']), (2, 2))
        self.assertEqual(self.results(encoded('all', group('all',[{'field':'value','min':0,'max':0}])))['total'], 0)
        self.players[0].team_addr = self.players[0].contract_addr = None
        self.players[0].club = ''
        self.assertEqual(self.results(encoded('all', group('all',[{'field':'value','max':0}])))['total'], 1)

    def test_reject_invalid_and_unbounded_groups(self):
        valid = {'field':'Strength','min':14}
        bad = [
            encoded('xor', group('all', [valid])), encoded('any'), encoded('all', group('any', [])),
            encoded('any', *([group('all',[valid])] * 9)), encoded('any', group('any',[valid]*49)),
            encoded('any', group('at_least',[valid], count=0)), encoded('any', group('at_least',[valid], count=True)),
            encoded('any', group('at_least',[valid], count=2)), encoded('all', group('or',[valid])),
            encoded('all', group('all',[valid,valid])), encoded('all', group('all',[{'field':'age'}])),
            encoded('all', group('any',[{'field':'Missing','min':1}])),
            encoded('all', group('all',[{'field':'Strength','min':0}])),
            encoded('all', group('any',[{'field':'Strength','min':16,'max':14}])),
            encoded('all', group('any',[{'field':'ca','min':201}])),
            encoded('all', group('any',[{'field':'ca','min':False}])),
            encoded('all', group('all',[dict(field='Strength', min='14')])),
            'null', 'bad json', '['*1100 + '0' + ']'*1100, ' '*9000]
        for payload in bad:
            with self.subTest(payload=payload[:70]), self.assertRaises(ValueError):
                scout_conditions.parse(payload, scouting.ATTRIBUTES)
        self.assertIsNone(scout_conditions.parse(None, scouting.ATTRIBUTES))


if __name__ == '__main__':
    unittest.main()
