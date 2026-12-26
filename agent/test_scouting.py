"""Search semantics and similarity regressions, with no live FM dependency."""
import datetime as dt
import json
from pathlib import Path
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import scouting
import selection
import tactic_config

TODAY = dt.date(2026, 7, 1)


def player(uid, **changes):
    p = scouting.fm26.Player(address=uid + 100, uid=uid, ca=120, pa=170,
        dob=dt.date(2008, 1, 1), height_cm=180, reputation_home=1000,
        reputation_current=1000, reputation_world=1000,
        raw={a: 75 for a in scouting.ATTRIBUTES}, positions={'ST': 20},
        attributes={a: 15 for a in scouting.ATTRIBUTES})
    p.first_name, p.last_name, p.club = 'Player', str(uid), 'RAN'
    p.team_addr, p.contract_addr = 1000, 2000
    p.value, p.wage, p.contract_expiry = 2000000, 10000, dt.date(2027, 1, 1)
    for key, value in changes.items():
        setattr(p, key, value)
    return p


def rangers_shape():
    preset = tactic_config.DIRECTORY / 'fm27_rangers_2413.json'
    return tactic_config.validate(json.loads(preset.read_text(encoding='utf8')))


class SearchTests(unittest.TestCase):
    def test_all_position_scores_agree_across_live_and_saved_views(self):
        import sessions
        import world
        from tactic import ROLE

        model = selection.matchlab
        self.assertEqual(set(ROLE), set(model.POSITIONS))
        p = player(7, positions=dict.fromkeys(ROLE, 20))
        saved = sessions.normalise({'attributes': p.raw, 'positions': p.positions})
        ranks = world.Rankings([p], TODAY)
        profile = model.describe(p.raw, p.positions, scale_score=ranks.position_score)
        natural = {r['position']: r['score'] for r in ranks.natural_positions(p)}
        for position in model.POSITIONS:
            with self.subTest(position=position):
                slot = world.position_slot(position)
                expected = model.score(p.raw, position)
                row, = self.search([p], pos=position)['rows']
                self.assertEqual(row['meta'], 99)
                self.assertAlmostEqual(row['potential_meta'], 99 * model.potential_score(p.raw, position, p.ca, p.pa, row['age']) / expected)
                self.assertEqual(selection.fit(p, slot), expected)
                self.assertEqual(ranks.summary(p, slot)['score'], 99)
                self.assertEqual(natural[position], 99)
                self.assertEqual(profile['scores'][position], 99)
                self.assertAlmostEqual(sum(term['points'] for term in profile['contributions'][position]), 99)
                self.assertEqual(saved['meta_positions'][position], expected)

    def search(self, players, **query):
        return scouting.search(players, TODAY, query)

    def test_role_meta_uses_the_tactical_board_across_pools_pages_and_shortlist(self):
        shape = rangers_shape()
        left_dm, right_dm = (next(s for s in shape if s[0] == sid) for sid in ('DML', 'DMR'))
        anchor, defender, creator, unknown = [player(i, positions={'DM': 20}) for i in range(1, 5)]
        anchor.raw = dict.fromkeys(scouting.ATTRIBUTES, 98)
        defender.raw.update(Tackling=95, Concentration=95, Passing=40, Vision=40)
        creator.raw.update(Tackling=40, Concentration=40, Passing=95, Vision=95)
        unknown.pa = 0
        outsider = player(5, positions={'DM': 10})
        players = [anchor, defender, creator, unknown, outsider]
        ranks = scouting.world.Rankings(players, TODAY)
        pool = {p.address for p in players[1:]}
        def run(**q):
            return scouting.search(players, TODAY, q, ranks=ranks, shape=shape, pool=pool)
        for slot in (left_dm, right_dm):
            query = dict(slot=slot[0], sort='role_meta')
            rows = run(**query)['rows']
            self.assertEqual(len(rows), 3)
            self.assertLess(rows[0]['role_meta'], 99)
            for row in rows:
                p = next(p for p in players if p.uid == row['uid'])
                self.assertEqual((row['role_slot'], row['role_name']), (slot[0], slot[1]))
                self.assertEqual(row['role_score_basis'], 'role')
                self.assertEqual(row['role_meta'], ranks.summary(p, slot)['score'])
                self.assertEqual(row['potential_role_meta'], ranks.potential_slot_score(p, slot, row['age']))
            self.assertEqual(run(limit='1', offset='1', **query)['rows'][0]['uid'], rows[1]['uid'])
            self.assertEqual(run(minrolemeta=str(rows[1]['role_meta']), **query)['total'], 2)
            self.assertEqual(run(maxrolemeta=str(rows[1]['role_meta']), **query)['total'], 2)
            for direction in ('asc', 'desc'):
                potential = dict(slot=slot[0], sort='potential_role_meta', direction=direction)
                all_rows = run(**potential)['rows']
                self.assertIsNone(all_rows[-1]['potential_role_meta'])
                self.assertEqual(run(minpotentialrolemeta='0', **potential)['total'], 2)
                self.assertEqual(run(maxpotentialrolemeta='200', **potential)['total'], 2)
                self.assertEqual(scouting.search(players, TODAY, dict(potential, limit='1'), ranks=ranks,
                                                 shape=shape, pool=pool, shortlist=True), [r['uid'] for r in all_rows])
        for p in players[1:]:
            row, = run(slot='best', uid=str(p.uid))['rows']
            if p == outsider:
                self.assertEqual((row['role_slot'], row['role_meta'], row['potential_role_meta']), (None, None, None))
                self.assertEqual(run(slot='best', uid=str(p.uid), minrolemeta='0')['total'], 0)
                continue
            best = max((left_dm, right_dm), key=lambda s: ranks.eligible_slot_score(p, s))
            self.assertEqual(row['role_slot'], best[0])
            self.assertEqual(row['potential_role_meta'], ranks.potential_slot_score(p, best, row['age']))
        self.assertNotEqual(run(slot='DML', uid='2')['rows'][0]['role_meta'],
                            run(slot='DMR', uid='2')['rows'][0]['role_meta'])

    def test_slot_search_screens_the_slots_position_then_its_role(self):
        players = [player(i, positions={'DM': 15, 'ST': 20}) for i in range(1, 4)]
        players[1].raw['Passing'] = 95
        players[2].raw.update(Acceleration=95, Passing=5)
        shape = rangers_shape()
        def search(**extra):
            return scouting.search(players, TODAY, {'slot':'DMR', **extra}, shape=shape)['rows']
        self.assertEqual([row['uid'] for row in search()], [3, 2, 1])
        self.assertTrue(all(row['meta_pos'] == 'DM' for row in search()))
        self.assertEqual(search(sort='role_meta')[0]['uid'], 2)

    def test_role_replacements_rank_against_reference_across_pools(self):
        reference, creator, twin, weaker, incomplete = [player(i, positions={'DM':20}) for i in range(1, 6)]
        creator.ca = 95
        creator.raw.update(Passing=90, Vision=90)
        twin.raw.update(Crossing=5, LeftFoot=15, RightFoot=30)
        weaker.raw['FirstTouch'] = 65
        incomplete.raw['Teamwork'] = 0
        outsider = player(6, positions={'DM':10})
        players = [reference, creator, twin, weaker, incomplete, outsider]
        # The incumbent can be outside the subset being searched.
        pool = {p.address for p in players if p != reference}
        q = {'slot':'DMR', 'replace':selection.player_key(reference), 'sort':'role_gain'}
        def search(**extra):
            return scouting.search(players, TODAY, {**q, **extra}, shape=rangers_shape(), pool=pool)
        data = search()
        self.assertEqual([r['uid'] for r in data['rows']], [2, 3, 4])
        self.assertEqual(data['reference']['role'], 'DLP')
        for row in data['rows']:
            self.assertAlmostEqual(row['role_gain'], row['role_meta'] - data['reference']['role_meta'])
        self.assertEqual(data['rows'][1]['role_gain'], 0)
        self.assertEqual(data['rows'][1]['similarity'], 100)
        self.assertGreater(data['rows'][0]['recruitment_score'], data['rows'][1]['recruitment_score'])
        self.assertIn('Role attribute quality', data['rows'][0]['score_breakdown'])
        self.assertEqual(data['rows'][2]['shortfalls'], [{'attribute':'FirstTouch','difference':-2.0}])
        self.assertEqual(search(sort='similarity', limit='1')['rows'][0]['uid'], 3)
        self.assertEqual(search(direction='asc', limit='1')['rows'][0]['uid'], 4)
        for extra in ({'replace':''}, {'slot':'best'}, {'replace':selection.player_key(outsider)},
                      {'similar':selection.player_key(twin)}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                search(**extra)

    def test_accents_in_player_or_club_name(self):
        row = player(11, first_name='José', last_name='Núñez', club='São Paulo')
        self.assertEqual(self.search([row], uid='jose nunez', club='SAO')['total'], 1)
        self.assertEqual(self.search([row], uid='NÚÑEZ', club='SÃO')['total'], 1)
        self.assertEqual(self.search([row], uid='11')['total'], 1)

    def test_club_search_accepts_full_name_and_archived_abbreviation(self):
        row = player(11, club='Man Ci', playing_club_name='Manchester City')
        for query in ('manchester city','Man Ci'):
            self.assertEqual(self.search([row],club=query)['rows'][0]['club'],'Manchester City')
        row.playing_club_name = None
        self.assertEqual(self.search([row],club='Man Ci')['rows'][0]['club'],'Man Ci')

    def test_role_search_reuses_indexes_and_applies_foot_and_familiarity_rules(self):
        shape = rangers_shape()
        left = player(1, positions={'DC': 15})
        left.raw.update(LeftFoot=100, RightFoot=35)
        right = player(2, positions={'DC': 20})
        right.raw.update(LeftFoot=35, RightFoot=100)
        striker = player(3)
        missing = player(4, raw={})
        players = [left, right, striker, missing]
        ranks = scouting.world.Rankings(players, TODAY)
        def run(slot):
            return scouting.search(players, TODAY, {'slot': slot}, ranks=ranks, shape=shape)['rows']
        self.assertEqual([r['uid'] for r in run('DCL')], [1])
        self.assertEqual([r['uid'] for r in run('DCR')], [2])
        self.assertEqual([r['uid'] for r in run('STL')], [3])
        self.assertEqual([r['uid'] for r in run('STR')], [3])
        # All three striker scores tie at 99; tactic order selects STL.
        self.assertEqual(next(r['role_slot'] for r in run('best') if r['uid'] == 3), 'STL')
        with patch.object(ranks, 'board', side_effect=AssertionError('cached index expected')):
            self.assertEqual(len(run('best')), 4)
        with patch.object(selection, 'MINIMUM', 16):
            self.assertEqual(run('DCL'), [])

    def test_role_search_without_positional_attributes_and_unconfigured_fallback(self):
        p = player(1)
        striker = next(slot for slot in rangers_shape() if slot[0] == 'ST')
        del p.raw['Pace']
        row, = scouting.search([p], TODAY, {'slot':'ST'}, shape=[striker])['rows']
        self.assertIsNone(row['meta'])
        self.assertEqual((row['role_score_basis'], row['role_meta']), ('role', 99))
        self.assertGreater(row['potential_role_meta'], 99)
        p.raw['Pace'] = 75
        fallback = (striker[0], 'Unconfigured role', *striker[2:])
        row, = scouting.search([p], TODAY, {'slot':'ST'}, shape=[fallback])['rows']
        self.assertEqual((row['role_score_basis'], row['role_meta']), ('position', 99))
        self.assertEqual(row['potential_role_meta'], row['potential_meta'])

    def test_anchor_uses_whole_loaded_position_even_when_the_search_is_filtered(self):
        target = player(1, club='Rangers', positions={'DL': 20, 'DR': 20})
        left_leader = player(2, club='Ajax', positions={'DL': 20}, raw=dict.fromkeys(scouting.ATTRIBUTES, 95))
        unqualified = player(3, club='Ajax', positions={'DL': 14}, raw=dict.fromkeys(scouting.ATTRIBUTES, 100))
        players = [target, left_leader, unqualified]
        left, = self.search(players, pos='DL', club='Rangers')['rows']
        raw_score = selection.matchlab.score(target.raw, 'DL')
        leader = selection.matchlab.score(left_leader.raw, 'DL')
        self.assertAlmostEqual(left['meta'], 99 * raw_score / leader)
        self.assertEqual(self.search(players, pos='DL', minmeta=99, club='Rangers')['rows'], [])
        # Identical left/right attribute weights, distinct eligible populations.
        best, = scouting.search(players, TODAY, {}, pool={target.address})['rows']
        self.assertEqual((best['meta_pos'], best['meta']), ('DR', 99))
        self.assertEqual(self.search(players, sort='meta')['rows'][0]['meta'], 99)

    def test_potential_meta_sorts_and_filters_full_pool_in_current_position(self):
        players = [player(1, ca=120, pa=120), player(2, ca=120, pa=180), player(3, pa=0)]
        rows = self.search(players, sort='potential_meta')['rows']
        self.assertEqual([r['uid'] for r in rows], [2, 1, 3])
        self.assertIsNone(rows[-1]['potential_meta'])
        self.assertGreater(rows[0]['potential_meta'], 99)
        self.assertEqual(rows[0]['meta'], rows[1]['meta'])
        self.assertEqual(rows[1]['potential_meta'], rows[1]['meta'])
        for direction, order in [('asc', [1, 2, 3]), ('desc', [2, 1, 3])]:
            q = {'sort': 'potential_meta', 'direction': direction, 'limit': '1'}
            self.assertEqual(self.search(players, **q)['rows'][0]['uid'], order[0])
            self.assertEqual(scouting.search(players, TODAY, q, shortlist=True), order)
        for bound in ('minpotentialmeta', 'maxpotentialmeta'):
            self.assertEqual(self.search(players, **{bound: '0' if bound.startswith('min') else '200'})['total'], 2)
        threshold = str(rows[0]['potential_meta'])
        self.assertEqual([r['uid'] for r in self.search(players, minpotentialmeta=threshold)['rows']], [2])

    def test_selected_meta_and_recruitment_quality_share_the_ip_score(self):
        p = player(41, positions={'AMC':15,'DM':20})
        row, = scouting.search([p], TODAY, {'pos':'AMC'})['rows']
        slot = ('AMCL','CHM','DM',['AMC'],'',0,0,0,0,['DM'])
        self.assertEqual(row['meta'],99)
        self.assertEqual(row['meta_pos'],'AMC')
        self.assertEqual(row['score_breakdown']['Underlying attribute quality']['score'], round(selection.fit(p,slot),2))
        del p.raw['Pressure']
        incomplete, = scouting.search([p], TODAY, {'pos':'AMC'})['rows']
        self.assertIsNone(incomplete['meta'])
        self.assertIsNone(incomplete['recruitment_score'])
        self.assertIsNotNone(scouting.search([p], TODAY, {'pos':'DM'})['rows'][0]['meta'])

    def test_world_rank_and_position_sort_before_pagination(self):
        ps=[player(1), player(2), player(3)]
        ps[0].raw={a:80 for a in scouting.ATTRIBUTES}
        ps[1].raw={a:70 for a in scouting.ATTRIBUTES}
        ps[2].raw={a:60 for a in scouting.ATTRIBUTES}
        result=self.search(ps,sort='world',direction='desc',limit='1')
        self.assertEqual(result['rows'][0]['uid'],3)
        result=self.search(ps,sort='world',direction='asc',limit='1',offset='1')
        self.assertEqual(result['rows'][0]['uid'],2)
        ps[2].positions={'GK':20}
        result=self.search(ps,sort='pos',direction='asc',limit='1')
        self.assertEqual(result['rows'][0]['uid'],3)

    def test_all_retained_records_including_unknowns_and_outside_recruitment_ages(self):
        ps = [player(1, dob=dt.date(2013, 1, 1)), player(2, dob=dt.date(1970, 1, 1)),
              player(3, dob=None, ca=0, pa=0, raw={})]
        result = self.search(ps)
        self.assertEqual(result['total'], 3)
        unknown = next(r for r in result['rows'] if r['uid'] == 3)
        self.assertIsNone(unknown['age']); self.assertIsNone(unknown['meta'])
        self.assertIsNone(unknown['ca']); self.assertIsNone(unknown['headroom'])
        self.assertEqual(self.search(ps, minca='1')['total'], 2)

    def test_combined_wonderkid_filters_and_displayed_scale(self):
        good, old, expensive, weak = player(1), player(2, dob=dt.date(2000,1,1)), player(3,value=4000000), player(4)
        weak.raw['Professionalism']=70; weak.attributes['Professionalism']=14
        r = self.search([good,old,expensive,weak], maxage='18', minpa='160', maxvalue='3000000',
                        attributes=json.dumps({'Professionalism':{'min':15},'InjuryProneness':{'max':15}}))
        self.assertEqual([p['uid'] for p in r['rows']], [1])

    def test_unknown_fee_and_wage_are_not_free(self):
        ps=[player(1,value=0),player(2,value=0,team_addr=0,club=None,contract_addr=0,wage=None),player(3,wage=0)]
        self.assertEqual([r['uid'] for r in self.search(ps,maxvalue='0')['rows']], [2])
        self.assertEqual([r['uid'] for r in self.search(ps,maxwage='0')['rows']], [3])

    def test_value_is_not_reported_as_a_verified_asking_price(self):
        ps = [player(1, value=3000000), player(2, value=0),
              player(3, team_addr=0, club=None, contract_addr=0),
              player(4, value=14000, asking_price=13750), player(5, asking_price=0)]
        for direction in ('asc', 'desc'):
            rows = self.search(ps, sort='asking_price', direction=direction)['rows']
            self.assertEqual([r['asking_price'] for r in rows[:2]],
                             [0, 13750] if direction == 'asc' else [13750, 0])
            self.assertTrue(all(r['asking_price'] is None for r in rows[2:]))
        result = self.search(ps, sort='value', direction='desc', limit='1')
        self.assertEqual(result['rows'][0]['value'], 3000000)
        self.assertIsNone(result['rows'][0]['asking_price'])

    def test_unattached_requires_absent_team_and_contract(self):
        ps = [player(1, team_addr=0, contract_addr=0, club=None),
              player(2, club=None, contract_addr=0),
              player(3, team_addr=0, club=None), player(4)]
        rows = {r['uid']: r for r in self.search(ps)['rows']}
        self.assertEqual(rows[1]['club'], 'Unattached')
        self.assertIsNone(rows[2]['club'])
        self.assertIsNone(rows[3]['club'])
        self.assertEqual(rows[4]['club'], 'RAN')
        for query in ({'contract': 'free'}, {'club': 'Unattached'}):
            self.assertEqual([r['uid'] for r in self.search(ps, **query)['rows']], [1])

    def test_contract_dates_and_club_filter(self):
        ps=[player(1),player(2,contract_expiry=None),player(3,contract_expiry=dt.date(2026,1,1))]
        self.assertEqual(self.search(ps,contract='expiring')['total'],1)
        self.assertEqual(self.search(ps,expiry_before='2027-01-01')['total'],2)
        self.assertEqual(self.search(ps,club='ran')['total'],3)
        self.assertEqual(self.search([player(9,club='Ranger')],club='Rangers')['total'],1)

    def test_paging_sort_unknown_last_and_duplicate_uid(self):
        ps=[player(i,wage=i*10) for i in range(1,7)]
        ps[-1].wage=None; ps[1].uid=ps[0].uid
        a=self.search(ps,sort='wage',direction='asc',limit='2')
        b=self.search(ps,sort='wage',direction='asc',limit='2',offset='2')
        self.assertEqual([r['wage'] for r in a['rows']+b['rows']], [10,20,30,40])
        self.assertNotEqual(a['rows'][0]['addr'],a['rows'][1]['addr'])
        for direction in ('asc','desc'):
            self.assertIsNone(self.search(ps,sort='wage',direction=direction)['rows'][-1]['wage'])
        self.assertEqual(self.search(ps,offset='999',limit='2')['offset'],4)

    def test_attributes_columns_and_missing_data(self):
        a,b=player(1),player(2); b.raw['Professionalism']=0
        r=self.search([a,b],columns='Professionalism',sort='Professionalism',direction='asc')
        self.assertEqual(r['rows'][0]['attributes'],{'Professionalism':15})
        self.assertIsNone(r['rows'][1]['attributes']['Professionalism'])
        self.assertEqual(self.search([a,b],attributes='{"Professionalism":{"min":1}}')['total'],1)

    def test_shortlist_includes_every_filtered_page_in_search_order(self):
        players = [player(i, wage=i) for i in range(1, 620)]
        query = {'minwage': '10', 'maxwage': '614', 'sort': 'wage', 'direction': 'desc',
                 'offset': '100', 'limit': '100'}
        ids = scouting.search(players, TODAY, query, shortlist=True)
        self.assertEqual(ids, list(range(614, 9, -1)))
        self.assertEqual(ids[100:200], [r['uid'] for r in self.search(players, **query)['rows']])

    def test_reject_malformed_constraints(self):
        for query in ({'minpa':'180','maxpa':'160'}, {'maxwage':'NaN'}, {'offset':'-1'},
                      {'limit':'1.5'}, {'limit':'201'}, {'attributes':'[]'},
                      {'attributes':'{"NoSuchAttribute":{"min":15}}'},
                      {'attributes':'{"Pace":{"min":21}}'}, {'sort':'nope'},
                      {'minpotentialmeta':'inf'}, {'minpotentialmeta':'80','maxpotentialmeta':'70'},
                      {'slot':'unknown'}, {'sort':'role_meta'}, {'minrolemeta':'60'},
                      {'minpotentialrolemeta':'90','maxpotentialrolemeta':'85'},
                      {'direction':'nope'}, {'expiry_before':'bad'}, {'similar':'missing'}):
            with self.subTest(query=query), self.assertRaises(ValueError): self.search([player(1)],**query)

    def test_similarity_identity_shortfalls_feet_position_and_unknowns(self):
        reference,clone,weak,strong=player(1),player(2),player(3),player(4)
        for a in scouting.ATTRIBUTES:
            weak.raw[a]=65; strong.raw[a]=85
        self.assertEqual(scouting.similarity(reference,clone,'ST')['score'],100)
        self.assertLess(scouting.similarity(reference,weak,'ST')['score'],scouting.similarity(reference,strong,'ST')['score'])
        clone.raw['LeftFoot']=40
        self.assertLess(scouting.similarity(reference,clone,'ST')['score'],100)
        clone.positions['ST']=15
        self.assertLess(scouting.similarity(reference,clone,'ST')['score'],95)
        clone.raw['LeftFoot']=0
        self.assertIsNone(scouting.similarity(reference,clone,'ST'))

    def test_reference_excluded_and_stable_identity_after_reload(self):
        a,b=player(1),player(2); key=selection.player_key(a); a.address=9999
        r=self.search([a,b],similar=key,sort='similarity')
        self.assertEqual(r['total'],1); self.assertEqual(r['rows'][0]['uid'],2)
        self.assertEqual(r['rows'][0]['similarity'],100)
        self.assertIn('not Genie Scout',r['similarity_note'])

    def test_ambiguous_reference_identity_is_not_silently_resolved(self):
        a, b = player(1), player(1, address=9999)
        with self.assertRaisesRegex(ValueError, 'ambiguous identity'):
            self.search([a,b], similar=selection.player_key(a))

    def test_score_cache_is_invalidated_by_update_and_population_change(self):
        index = scouting.SearchIndex()
        rose = SimpleNamespace(players=[player(1)], loaded_at=1, today=lambda: TODAY)
        with patch.object(scouting.engine, 'best_position', wraps=scouting.engine.best_position) as score:
            index.search(rose, {}); index.search(rose, {'direction':'asc'})
            self.assertEqual(score.call_count, 1)
            rose.loaded_at = 2
            index.search(rose, {})
            self.assertEqual(score.call_count, 2)
            rose.players = [player(2)]
            index.search(rose, {})
            self.assertEqual(score.call_count, 3)


class SearchApiTests(unittest.TestCase):
    def test_saved_role_ratings_follow_slot_eligibility_and_project_the_same_role(self):
        import server
        preset = json.loads((server.tactic_config.DIRECTORY / 'fm27_rangers_2413.json').read_text())
        shape = server.tactic_config.validate(preset)
        striker = player(1)
        striker.raw.update(LeftFoot=100, RightFoot=55)
        rose = scouting.engine.Rose()
        rose.players, rose.loaded_at = [striker], 1
        saved = {'raw': striker.raw, 'ca': striker.ca, 'pa': striker.pa, 'age': 19}
        with patch.object(server, 'ROSE', rose):
            current, unfamiliar, legacy = server.snapshot_scores({'tactic': preset, 'players': [
                {**saved, 'positions': striker.positions}, {**saved, 'positions': {'ST': None}},
                {'raw':striker.raw, 'positions':striker.positions},
            ]})['rows']
        for slot in shape:
            sid = slot[0]
            fit = selection.eligible_fit(striker, slot)
            if fit is not None:
                self.assertEqual(current['slot_scores'][sid], 99)
                self.assertAlmostEqual(current['slot_potential_scores'][sid],
                                       99 * selection.potential_fit(striker, slot, 19) / fit)
                self.assertEqual(legacy['slot_scores'][sid], 99)
            else:
                self.assertIn(sid, current['slot_issues'])
                self.assertIsNone(current['slot_scores'][sid])
                self.assertIsNone(current['slot_potential_scores'][sid])
            self.assertIsNone(unfamiliar['slot_scores'][sid])
            self.assertIsNone(legacy['slot_potential_scores'][sid])

    def test_snapshot_potential_meta_uses_saved_ability_and_age(self):
        import server
        p = player(1)
        legacy = {'raw': p.raw, 'positions': p.positions}
        snapshots = [legacy, {**legacy, 'ca': 100, 'pa': 160, 'age': 18},
                     {**legacy, 'ca': 100, 'pa': 160, 'age': 26}, {**legacy, 'positions': {}}]
        rose = scouting.engine.Rose()
        rose.players, rose.loaded_at = [p], 1
        with patch.object(server, 'ROSE', rose), server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                request = Request(f'http://127.0.0.1:{http.server_port}/api/snapshot-meta',
                                  data=json.dumps({'players': snapshots}).encode())
                with urlopen(request) as response:
                    old, projected, veteran, ineligible = json.load(response)['rows']
            finally:
                http.shutdown()
                thread.join(timeout=5)
        self.assertIsNone(old['potential_meta'])
        self.assertEqual(old['meta'], projected['meta'])
        self.assertGreater(projected['potential_meta'], veteran['potential_meta'])
        self.assertGreater(veteran['potential_meta'], projected['meta'])
        self.assertEqual(projected['meta'], 99)
        self.assertAlmostEqual(projected['potential_meta'], 99 * server.matchlab.potential_score(
            p.raw, projected['position'], 100, 160, 18) / server.matchlab.score(p.raw, projected['position']))
        self.assertIsNone(ineligible['potential_meta'])

    def test_offline_snapshot_has_no_invented_world_benchmark(self):
        import server
        p = player(1)
        with patch.object(server, 'ROSE', scouting.engine.Rose()):
            response = server.snapshot_scores([{'raw': p.raw, 'positions': p.positions, 'ca': p.ca, 'pa': p.pa}])
        self.assertIsNone(response['snapshot'])
        row, = response['rows']
        self.assertIsNone(row['meta'])
        self.assertIsNone(row['potential_meta'])
        self.assertTrue(all(s is None for s in row['scores'].values()))

    def test_tactic_search_and_shortlist_use_the_same_slot_and_selection_policy(self):
        import server
        rose = scouting.engine.Rose()
        rose.players, rose.loaded_at, rose.game_date = [player(1), player(2), player(3, positions={'GK':20})], 1, TODAY
        rose.build = SimpleNamespace(name='FM27')
        query = '?team=0x123&tactic=config:fm27_rangers_2413&slot=STL&sort=role_meta&limit=1'
        with (patch.object(server, 'ROSE', rose), patch.object(server, 'SCOUTING', scouting.SearchIndex()),
              patch.object(server, 'own_team', return_value=0x123) as team,
              patch.object(server, 'detail_shape', return_value=rangers_shape()) as shape,
              server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as http):
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            base = f'http://127.0.0.1:{http.server_port}/api/players'
            try:
                with urlopen(base + query) as response:
                    result = json.load(response)
                team.assert_called_once_with(0x123)
                shape.assert_called_once_with(0x123, 'config:fm27_rangers_2413')
                self.assertEqual(result['total'], 2)
                row, = result['rows']
                self.assertEqual((row['role_slot'], row['role_name'], row['role_meta']), ('STL', 'DLF', 99))
                export = Request(base + '/shortlist' + query + '&snapshot=' + result['snapshot'], method='POST')
                with patch.object(server.fm_shortlist, 'save', return_value={'count':2}) as save:
                    with urlopen(export) as response:
                        self.assertEqual(json.load(response)['count'], 2)
                    save.assert_called_once_with([1, 2], TODAY)
                    with patch.object(selection, 'MINIMUM', 16), self.assertRaises(HTTPError) as changed:
                        urlopen(export)
                    self.assertEqual(changed.exception.code, 409)
                    self.assertEqual(save.call_count, 1)
            finally:
                http.shutdown()
                thread.join(timeout=5)

    def test_population_paging_validation_and_existing_chart_metadata(self):
        import server
        rose = scouting.engine.Rose()
        rose.players = [player(1), player(2, ca=0, pa=0, dob=None, raw={})]
        rose.game_date, rose.loaded_at = TODAY, 1
        rose.rep_curve, rose._inv = {100: 1000, 150: 5000}, [(1000, 100), (5000, 150)]
        http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        with patch.object(server, 'ROSE', rose), patch.object(server, 'SCOUTING', scouting.SearchIndex()):
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            base = f'http://127.0.0.1:{http.server_port}'
            try:
                with urlopen(base + '/api/players?limit=1') as response:
                    data = json.load(response)
                self.assertEqual(data['total'], 2)
                self.assertEqual(len(data['rows']), 1)
                rose.build = SimpleNamespace(name='FM27')
                export = base + '/api/players/shortlist?limit=1&snapshot=' + data['snapshot']
                with patch.object(server.fm_shortlist, 'save', return_value={'count': 2}) as save:
                    with urlopen(Request(export, method='POST')) as response:
                        self.assertEqual(json.load(response)['count'], 2)
                    save.assert_called_once_with([1, 2], TODAY)
                    rose.loaded_at = 2
                    with self.assertRaises(HTTPError) as stale:
                        urlopen(Request(export, method='POST'))
                    self.assertEqual(stale.exception.code, 409)
                    self.assertEqual(save.call_count, 1)
                row = data['rows'][0]
                self.assertTrue(row['market_known'])
                self.assertTrue({'rep', 'projected', 'surplus', 'market_ca', 'role'} <= row.keys())
                with urlopen(base + '/api/players?limit=1&offset=1') as response:
                    data = json.load(response)
                self.assertFalse(data['rows'][0]['market_known'])
                with self.assertRaises(HTTPError) as error:
                    urlopen(base + '/api/players?minpa=180&maxpa=160')
                self.assertEqual(error.exception.code, 400)
                self.assertIn('cannot exceed', json.load(error.exception)['error'])
                # Persistent links resolve by identity after memory addresses change.
                identity = selection.player_key(rose.players[0])
                rose.players[0].address = 9999
                with urlopen(base + '/api/player/key:' + identity) as response:
                    profile = json.load(response)
                self.assertEqual(profile['addr'], hex(9999))
                self.assertEqual(profile['key'], identity)
                self.assertIsNone(profile['asking_price'])
                self.assertEqual(profile['potential_meta'][row['meta_pos']], row['potential_meta'])
                with self.assertRaises(HTTPError) as error:
                    urlopen(base + '/api/player/0x65')
                self.assertEqual(error.exception.code, 404)
                rose.players.append(player(1, address=8888))
                for key in ('1', 'key:' + identity):
                    with self.assertRaises(HTTPError) as error:
                        urlopen(base + '/api/player/' + key)
                    self.assertEqual(error.exception.code, 409)
                for path in ('/scouting.js', '/workspace.css'):
                    with urlopen(base + path) as response:
                        self.assertEqual(response.status, 200)
            finally:
                http.shutdown(); http.server_close(); thread.join(timeout=5)


if __name__ == '__main__': unittest.main()
