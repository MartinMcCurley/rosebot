import json
import unittest

from test_scouting import TODAY, player, scouting
import scout_sort


class SearchOrderTests(unittest.TestCase):
    def test_no_natural_position_sorts_last_in_both_directions(self):
        players = [player(1,positions={}),player(2),player(3,positions={'DC':20})]
        for direction, expected in [('asc',[3,2,1]),('desc',[2,3,1])]:
            self.assertEqual(scouting.search(players,TODAY,{'sort':'pos','direction':direction},shortlist=True),expected)

    def test_three_mixed_directions_hidden_column_and_unknowns_before_paging(self):
        players = [player(i) for i in range(1, 7)]
        for p, ca, level, price in zip(players, [120,120,120,120,119,0],
                                        [13,13,13,0,20,20], [0,200,5000,5,1,1]):
            p.ca = ca
            p.raw['FirstTouch'] = level * 5
            p.attributes['FirstTouch'] = level
            p.value = price
        query = dict(sort='ca', direction='desc', then_sort=json.dumps([
            {'field':'FirstTouch','direction':'desc'}, {'field':'value','direction':'asc'}]))
        def ids(rows):
            return [row['uid'] for row in rows['rows']]
        expected = [2,3,1,4,5,6]
        self.assertEqual(ids(scouting.search(players, TODAY, query)), expected)
        self.assertEqual(ids(scouting.search(players, TODAY, dict(query, offset='2', limit='2'))), expected[2:4])
        self.assertEqual(scouting.search(players, TODAY, query, shortlist=True,
                         pool={p.address for p in players if p.uid != 3}), [2,1,4,5,6])

    def test_potential_secondary_is_evaluated_for_entire_pool(self):
        players = [player(i, pa=pa) for i, pa in enumerate([0,150,180,145],1)]
        def first(sort, then=None):
            q = {'sort':sort, 'limit':'1'}
            if then:
                q['then_sort'] = json.dumps([{'field':then,'direction':'desc'}])
            return scouting.search(players, TODAY, q)['rows'][0]
        self.assertEqual(first('ca','potential_meta')['uid'], first('potential_meta')['uid'])
        self.assertNotEqual(first('ca','potential_meta')['uid'], 1)

    def test_invalid_sort_spec_and_stable_final_tie(self):
        for spec in ('bad', '{}', 'null', '[{}]', '[1,2,3]', '[{"field":[],"direction":"asc"}]',
                '[{"field":"age","direction":"asc"}]', '[{"field":"value","direction":"x"}]',
                '[{"field":"foo","direction":"asc"}]', '[{"field":"value","direction":"asc"},{"field":"value","direction":"desc"}]'):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                scout_sort.keys({'sort':'age','then_sort':spec}, scouting.SORTS)
        rows = [{'address':2,'age':15}, {'address':1,'age':15}]
        self.assertEqual([r['address'] for r in scout_sort.order(rows,[('age','desc')])], [1,2])


if __name__ == '__main__':
    unittest.main()
