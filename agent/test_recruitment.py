"""Cost scenarios, role eligibility, custom models and score transparency."""
from test_scouting import player, TODAY
import scouting
import recruitment
import json
import unittest


class RecruitmentTests(unittest.TestCase):
    def search(self, players, **q): return scouting.search(players,TODAY,q)

    def test_costs_and_score_breakdown(self):
        r=self.search([player(1)],cost_years='2',wage_multiplier='1.5',extra_fees='500000')['rows'][0]
        self.assertEqual(r['commitment'],4060000)
        self.assertEqual(r['annual_wages'],780000)
        self.assertAlmostEqual(r['recruitment_score'],sum(c['points'] for c in r['score_breakdown'].values()),delta=.02)

    def test_unknown_cost_cannot_pass_budget_or_earn_score(self):
        a,b,c=player(1,value=0),player(2,wage=None),player(3,value=0,team_addr=0,club=None,contract_addr=0,wage=0)
        rows=self.search([a,b,c],sort='recruitment_score')['rows']
        self.assertEqual(rows[0]['uid'],3)
        self.assertTrue(all(r['recruitment_score'] is None for r in rows[1:]))
        self.assertEqual(self.search([a,b,c],maxcommitment='0')['total'],1)

    def test_role_requires_established_position_and_complete_attributes(self):
        a,b,c=player(1),player(2,positions={'GK':20}),player(3)
        c.raw['Finishing']=0
        result=self.search([a,b,c],rating='Forward',minrating='1')
        self.assertEqual([r['uid'] for r in result['rows']],[1])
        self.assertEqual(result['rows'][0]['scout_rating'],75)
        with self.assertRaises(ValueError): self.search([a],rating='Forward',pos='GK')

    def test_signed_weights_and_custom_rating_do_not_change_meta(self):
        a=player(1); a.raw['Pace']=100; a.raw['InjuryProneness']=1
        before=self.search([a])['rows'][0]['meta']
        after=self.search([a],rating='custom',weights='{"Pace":2,"InjuryProneness":-1}')['rows'][0]
        self.assertEqual(after['scout_rating'],100)
        self.assertEqual(after['meta'],before)
        a.raw['InjuryProneness']=100
        self.assertEqual(self.search([a],rating='custom',weights='{"InjuryProneness":-1}')['rows'][0]['scout_rating'],1)

    def test_budget_intersects_rating_and_sorts(self):
        ps=[player(1,value=1000000),player(2,value=5000000),player(3,value=2000000)]
        result=self.search(ps,rating='Forward',minrating='70',maxcommitment='4000000',sort='commitment',direction='asc')
        self.assertEqual([r['uid'] for r in result['rows']],[1,3])
        cheap=self.search(ps,sort='recruitment_score')['rows']
        self.assertEqual([r['uid'] for r in cheap],[1,3,2])

    def test_invalid_scenarios_and_weights(self):
        for q in ({'rating':'Fake'},{'rating':'custom','weights':'[]'},
                  {'rating':'custom','weights':'{"Pace":0}'},{'rating':'custom','weights':'{"Fake":1}'},
                  {'rating':'custom','weights':'{"Pace":11}'},{'rating':'custom','weights':'{"Pace":true}'},
                  {'minrating':'20'},{'sort':'scout_rating'},{'cost_years':'0'},
                  {'wage_multiplier':'NaN'},{'cost_benchmark':'0'},{'extra_fees':'-1'}):
            with self.subTest(q=q),self.assertRaises(ValueError): self.search([player(1)],**q)

    def test_high_pa_is_not_projected_growth(self):
        p=player(1,ca=200,pa=200,dob=None)
        row=self.search([p])['rows'][0]
        self.assertIsNone(row['recruitment_score'])
        self.assertEqual(row['score_breakdown']['Potential capacity']['score'],100)


if __name__=='__main__':unittest.main()
