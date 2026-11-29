"""Regression checks for the research index and its optional selection path."""
import tempfile
from unittest.mock import patch
import datetime
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import manager
import matchlab
import selection
import sessions
import tactic_config
import world


def player(n=1):
    raw = {a: 60 for a in engine.fm26.ATTRIBUTES + engine.fm26.PERSON_ATTRIBUTES}
    return SimpleNamespace(raw=raw, attributes={a: 12 for a in raw}, positions={'DC': 20, 'ST': 20},
                           ca=100, pa=150, address=n, uid=n, name=str(n), full_name=str(n),
                           dob=datetime.date(2000, 1, 1), club='Rangers')


class MatchLabTests(unittest.TestCase):
    def test_active_meta_selection_and_world_defaults_use_matchlab(self):
        a, b = player(1), player(2)
        a.positions = b.positions = {'GK': 20}
        a.raw['Agility'] = 90
        b.raw['Determination'] = 90
        slot = ('GK', 'BGK', 'SK', ['GK'])
        self.assertEqual(engine.meta_score(a, 'GK'), matchlab.score(a.raw, 'GK'))
        self.assertEqual(engine.best_position(a), ('GK', matchlab.score(a.raw, 'GK')))
        self.assertIs(selection.assign([a, b], [slot])['GK'], a)
        ranks = world.Rankings([a, b], datetime.date(2026, 10, 10))
        self.assertEqual(ranks.summary(a, slot)['rank'], 1)
        self.assertEqual(ranks.summary(a, slot, tactical=False)['rank'], 1)

    def test_scale_hand_calculation_and_subprecision(self):
        raw = player().raw
        for pos in matchlab.POSITIONS:
            self.assertAlmostEqual(matchlab.score(raw, pos, linear=True), 60)
            self.assertAlmostEqual(matchlab.score({a: 100 for a in raw}, pos), 100)
        raw['Agility'] = 75
        self.assertAlmostEqual(matchlab.score(raw, 'GK'), (75*100 + 60*(91+30+21+18+11+10))/281)
        before = matchlab.score(raw, 'ST')
        raw['Pace'] += 1
        self.assertGreater(matchlab.score(raw, 'ST'), before)

    def test_position_specific_marginal_effects(self):
        base = player().raw
        def change(attr, pos):
            modified = {**base, attr: 65}
            return matchlab.score(modified, pos) - matchlab.score(base, pos)
        self.assertGreater(change('JumpingReach', 'DC'), change('JumpingReach', 'DM'))
        self.assertGreater(change('Finishing', 'ST'), change('Finishing', 'DC'))
        self.assertGreater(change('Agility', 'GK'), change('Reflexes', 'GK'))
        self.assertGreater(change('Reflexes', 'GK'), change('Determination', 'GK'))

    def test_potential_meta_rescores_projected_attributes_at_the_same_position(self):
        raw = player().raw
        raw.update(Pace=99, Pressure=35, ImportantMatches=50, Determination=45)
        original = raw.copy()
        projected = {a: min(100, v + 5.5) for a, v in raw.items()}
        for a in ('Pressure', 'ImportantMatches', 'Determination'):
            projected[a] = raw[a]
        for pos in matchlab.POSITIONS:
            with self.subTest(pos=pos):
                expected = matchlab.score(projected, pos)
                self.assertAlmostEqual(matchlab.potential_score(raw, pos, 110, 121), expected)
                self.assertGreaterEqual(expected, matchlab.score(raw, pos))
                self.assertEqual(matchlab.potential_score(raw, pos, 121, 121), matchlab.score(raw, pos))
        self.assertEqual(raw, original)

    def test_potential_meta_requires_valid_ability_and_position_attributes(self):
        raw = player().raw
        for invalid in (None, 0, -1, 201, math.nan, math.inf, True, '100'):
            self.assertIsNone(matchlab.potential_score(raw, 'GK', invalid, 150))
            self.assertIsNone(matchlab.potential_score(raw, 'GK', 100, invalid))
        self.assertIsNone(matchlab.potential_score(raw, None, 100, 150))
        raw.pop('Reflexes')
        self.assertIsNone(matchlab.potential_score(raw, 'GK', 100, 150))
        self.assertIsNotNone(matchlab.potential_score(raw, 'ST', 100, 150))

    def test_missing_invalid_and_zero_weight_attributes(self):
        raw = player().raw
        for value in (None, 0, 101, math.nan, math.inf):
            self.assertIsNone(matchlab.score({**raw, 'Agility': value}, 'GK'))
        del raw['Finishing']
        self.assertIsNone(matchlab.score(raw, 'ST'))
        self.assertIsNotNone(matchlab.score(raw, 'DL'))

    def test_natural_preference_and_no_familiarity_in_meta(self):
        raw = player().raw
        raw['JumpingReach'] = 100
        self.assertEqual(matchlab.best(raw, {'DM': 20, 'DC': 19})[0], 'DM')
        self.assertEqual(matchlab.best(raw, {'DC': 15}), matchlab.best(raw, {'DC': 19}))
        self.assertEqual(matchlab.best(raw, {'DC': 14}), (None, None))

    def test_work_rate_flag_not_linear_reward(self):
        raw = player().raw
        before = matchlab.score(raw, 'ST')
        raw['WorkRate'] = 44
        self.assertTrue(matchlab.warnings(raw, 'ST'))
        self.assertEqual(matchlab.score(raw, 'ST'), before)
        raw['WorkRate'] = 45
        self.assertFalse(matchlab.warnings(raw, 'ST'))
        raw['WorkRate'] = 100
        self.assertEqual(matchlab.score(raw, 'ST'), before)

    def test_selection_and_world_cache_keep_models_separate(self):
        a, b = player(1), player(2)
        a.positions = b.positions = {'GK': 20}
        a.raw['Agility'] = 90
        b.raw['Determination'] = 90
        slot = ('GK', 'BGK', 'SK', ['GK'])
        self.assertIs(selection.assign([a, b], [slot], model='matchlab')['GK'], a)
        self.assertIs(selection.assign([a, b], [slot], model='grf')['GK'], b)
        ranks = world.Rankings([a, b], datetime.date(2026, 10, 10))
        self.assertEqual(ranks.summary(a, slot, model='matchlab')['rank'], 1)
        self.assertEqual(ranks.summary(b, slot, model='grf')['rank'], 1)
        original = engine.meta_score(a, 'GK')
        selection.explain(a, slot, 'matchlab')
        self.assertEqual(engine.meta_score(a, 'GK'), original)

    def test_phase_mapping_familiarity_and_missing_exclusion(self):
        p = player()
        p.positions = {'AMC': 20, 'MC': 10}
        slot = ('AMCL', 'CHM', 'CM', ['AMC'], '', 0, 0, 0, 0, ['MC'])
        report = selection.explain(p, slot, 'matchlab')
        self.assertTrue(report['eligible'])
        self.assertEqual([d['profile'] for d in report['phases']], ['AM', 'DM'])
        self.assertEqual(report['fit'], matchlab.score(p.raw, 'AMC'))
        self.assertEqual([ph['familiarity'] for ph in report['phases']], [20, 10])
        del p.raw['Pace']
        self.assertFalse(selection.eligible(p, slot, model='matchlab'))
        self.assertIsNone(matchlab.describe(p.raw, p.positions)['score'])
        with self.assertRaises(ValueError):
            selection.phase_score(p, 'AMC', 'CHM', 'unknown')


class RangersRoleTests(unittest.TestCase):
    def setUp(self):
        self.preset = json.loads((tactic_config.DIRECTORY / 'fm27_rangers_2413.json').read_text(encoding='utf8'))
        self.slots = {slot[0]: slot for slot in tactic_config.validate(self.preset)}

    def test_defenders_with_a_required_foot(self):
        left, right, both, unknown = [player(n) for n in range(1, 5)]
        for p in (left, right, both, unknown):
            p.positions = {'WBL': 20, 'WBR': 20, 'DC': 20}
        left.raw.update(LeftFoot=100, RightFoot=65)
        right.raw.update(LeftFoot=65, RightFoot=100)
        del unknown.raw['LeftFoot']
        ranks = world.Rankings([left, right, both, unknown], datetime.date.today())
        for sid, suited, opposite in [('WBL', left, right), ('WBR', right, left),
                                      ('DCL', left, right), ('DCR', right, left)]:
            with self.subTest(sid=sid):
                slot = self.slots[sid]
                for p in (suited, both):
                    self.assertEqual(selection.eligible_fit(p, slot), engine.meta_score(p, slot[3][0]))
                    self.assertTrue(selection.explain(p, slot)['eligible'])
                for p in (opposite, unknown):
                    self.assertIsNone(selection.eligible_fit(p, slot))
                    self.assertFalse(selection.explain(p, slot)['eligible'])
                    self.assertIsNone(ranks.summary(p, slot))
                    self.assertIsNotNone(ranks.summary(p, slot, tactical=False))
                with self.assertRaisesRegex(ValueError, 'foot'):
                    selection.assign([opposite], [slot], pins={sid: selection.player_key(opposite)})

    def test_configured_foot_preference_is_one_point_across_models(self):
        p = player()
        # Exercise both optional preferences independently of the active Rangers requirements.
        for slot in self.preset['slots']:
            if slot['id'] in ('DCL', 'DCR'):
                slot.pop('required_foot', None)
                slot['preferred_foot'] = 'left' if slot['id'] == 'DCL' else 'right'
        slots = {slot[0]: slot for slot in tactic_config.validate(self.preset)}
        for feet, dcl_penalty, dcr_penalty in [
                ((100, 65), 0, 1), ((65, 100), 1, 0), ((100, 100), 0, 0), ((0, 100), 1, 1)]:
            p.raw['LeftFoot'], p.raw['RightFoot'] = feet
            for sid, penalty in [('DCL', dcl_penalty), ('DCR', dcr_penalty)]:
                slot = slots[sid]
                for model in selection.MODELS:
                    with self.subTest(feet=feet, sid=sid, model=model):
                        base = selection.phase_score(p, 'DC', slot[1], model)
                        self.assertEqual(selection.eligible_fit(p, slot, model=model), base - penalty)
                        report = selection.explain(p, slot, model)
                        self.assertTrue(report['eligible'])
                        self.assertEqual(report['fit'], base - penalty)
                        self.assertEqual(report['foot_adjustment'], -penalty)
                        self.assertTrue(report['foot_rule'])
                        if model == 'matchlab':
                            self.assertEqual(selection.tactical_score(p.raw, slot), report['fit'])

    def test_centre_back_assignment_and_world_rank_each_side_separately(self):
        left, right = player(2), player(1)
        left.raw.update(LeftFoot=100, RightFoot=65)
        right.raw.update(LeftFoot=65, RightFoot=100, JumpingReach=62)
        dcl, dcr = self.slots['DCL'], self.slots['DCR']
        pool = [right, left]
        ranks = world.Rankings(pool, datetime.date.today())
        self.assertEqual(ranks.summary(right, dcl, tactical=False)['rank'], 1)
        self.assertEqual(ranks.summary(left, dcl)['rank'], 1)
        self.assertEqual(ranks.summary(right, dcr)['rank'], 1)
        self.assertEqual(selection.assign(pool, [dcl, dcr]), {'DCL': left, 'DCR': right})
        right.raw['JumpingReach'] = 100
        for slot, suited, opposite in [(dcl, left, right), (dcr, right, left)]:
            sid = slot[0]
            chart, _ = manager.depth_chart(pool, shape=[slot])
            self.assertEqual([p for p, score in chart[sid]], [suited])
            self.assertEqual(selection.assign([opposite], [slot]), {})
            with self.assertRaisesRegex(ValueError, 'footed'):
                manager.depth_chart(pool, shape=[slot], controls={'backups': {sid: selection.player_key(opposite)}})

    def test_in_game_panels_and_club_share(self):
        panels = {
            'ST': ('P', {'Composure', 'Acceleration', 'Concentration', 'Anticipation', 'Finishing', 'OffTheBall', 'Heading'}),
            'STL': ('DLF', {'Strength', 'Technique', 'Composure', 'FirstTouch', 'Finishing', 'OffTheBall'}),
            'DML': ('DM', {'Teamwork', 'Positioning', 'Concentration', 'Anticipation', 'Tackling'}),
            'DMR': ('DLP', {'Teamwork', 'Technique', 'Composure', 'FirstTouch', 'Passing', 'Decisions', 'Vision'}),
        }
        p = player()
        p.positions = {'DM': 20, 'ST': 20}
        p.raw.update(Technique=66, Heading=53, Teamwork=88)
        for sid, (role, attributes) in panels.items():
            with self.subTest(sid=sid):
                slot = self.slots[sid]
                breakdown = selection.explain(p, slot)['role_breakdown']
                self.assertEqual(breakdown['role'], role)
                self.assertEqual(set(breakdown['attributes']), attributes)
                self.assertEqual(breakdown['role_share'], .2)
                role_score = sum(p.raw[a] for a in attributes) / len(attributes)
                positional = matchlab.score(p.raw, slot[3][0])
                self.assertAlmostEqual(breakdown['role_fit'], role_score)
                self.assertEqual(breakdown['position_meta'], positional)
                self.assertAlmostEqual(selection.fit(p, slot), .8 * positional + .2 * role_score)
                self.assertEqual(selection.eligible_fit(p, slot), breakdown['score'])
        self.assertEqual(selection.fit(p, self.slots['STL']), selection.fit(p, self.slots['STR']))
        self.assertIsNone(selection.role_profile(self.slots['AMC']))
        self.assertIsNone(selection.role_profile(world.position_slot('DM')))
        positional_preset = self.preset.copy()
        del positional_preset['role_fit_share']
        for slot in tactic_config.validate(positional_preset):
            self.assertIsNone(selection.role_profile(slot))
            self.assertEqual(selection.fit(p, slot), matchlab.score(p.raw, slot[3][0]))

    def test_assignment_and_tactical_boards_reward_each_roles_attributes(self):
        for sid_a, sid_b, attr_a, attr_b in (('STL', 'ST', 'FirstTouch', 'OffTheBall'),
                                               ('DML', 'DMR', 'Tackling', 'Passing')):
            with self.subTest(pair=(sid_a, sid_b)):
                a, b = player(1), player(2)
                slot_a, slot_b = self.slots[sid_a], self.slots[sid_b]
                pos = slot_a[3][0]
                a.positions = b.positions = {pos: 20}
                a.raw[attr_a] = 100
                b.raw[attr_b] = 85
                self.assertEqual(engine.meta_score(a, pos), engine.meta_score(b, pos))
                self.assertEqual(selection.assign([a, b], [slot_a, slot_b]), {sid_a: a, sid_b: b})
                ranks = world.Rankings([a, b], datetime.date.today())
                self.assertEqual(ranks.summary(a, slot_a)['rank'], 1)
                for slot in (slot_a, slot_b):
                    result = ranks.summary(b, slot)
                    leader = max(selection.fit(p, slot) for p in (a, b))
                    self.assertAlmostEqual(result['score'], 99 * selection.fit(b, slot) / leader)
                    self.assertEqual(result['top10'][0]['score'], 99)
                    self.assertEqual((result['slot'], result['role']), (slot[0], slot[1]))
                self.assertEqual(ranks.summary(b, slot_b)['rank'], 1)
                half = (*slot_b[:13], .5)
                self.assertEqual(ranks.summary(b, half)['score'], ranks.slot_score(selection.fit(b, half), half))
                self.assertEqual(ranks.summary(b, slot_b, tactical=False)['score'], 99)

    def test_incomplete_inputs_scale_floor_and_role_edits(self):
        slot = self.slots['DMR']
        p = player()
        p.positions = {'DM': 20}
        for attr in ('Passing', 'Acceleration'):
            for invalid in (0, 101, None, True, float('nan'), float('inf')):
                with self.subTest(attr=attr, invalid=invalid):
                    p.raw[attr] = invalid
                    self.assertIsNone(selection.fit(p, slot))
                    self.assertFalse(selection.explain(p, slot)['eligible'])
            p.raw[attr] = 65
        p.raw['Passing'] = 1
        value = selection.fit(p, slot)
        p.raw['Passing'] = 5
        self.assertEqual(selection.fit(p, slot), value)
        self.assertIsNone(selection.role_profile((slot[0], 'CM', *slot[2:])))
        self.assertEqual(selection.role_profile((slot[0], 'Deep-Lying Playmaker', *slot[2:])), 'DLP')
        # Changing the OOP role cannot affect the in-possession score.
        self.assertEqual(selection.fit(p, (*slot[:2], 'AM', *slot[3:])), value)
        for invalid in (-.1, 1.1, None, True, '20%', float('nan'), float('inf')):
            with self.subTest(share=invalid), self.assertRaises(ValueError):
                tactic_config.validate({**self.preset, 'role_fit_share': invalid})


class CommunityEvidenceTests(unittest.TestCase):
    def test_published_coefficients(self):
        # Order follows post #41. Pressure uses the original values in parentheses.
        reference = {
            'ST': 'Pace:100 Acceleration:92 JumpingReach:79 Anticipation:46 Stamina:43 Finishing:37 Balance:32 Strength:30 Concentration:23 ImportantMatches:22 Dribbling:20 Pressure:18 Heading:14',
            'AM': 'Pace:100 Acceleration:80 JumpingReach:50 Strength:49 Stamina:45 Anticipation:36 Dribbling:35 Finishing:33 Concentration:27 LongShots:25 Pressure:24 Balance:19 Determination:18 Heading:16',
            'FB': 'Pace:100 Acceleration:83 Stamina:61 Dribbling:41 Anticipation:34 JumpingReach:33 Concentration:30 Strength:28 ImportantMatches:21 LongShots:20 Balance:19',
            'DM': 'Acceleration:100 Pace:64 Stamina:49 JumpingReach:38 Strength:33 Agility:25 Anticipation:24',
            'CB': 'JumpingReach:100 Acceleration:86 Pace:62 Balance:34 Stamina:33 Anticipation:30 Concentration:20 Strength:20 WorkRate:16 ImportantMatches:15 Pressure:14',
            'GK': 'Agility:100 Reflexes:91 AerialReach:30 Acceleration:21 Concentration:18 ImportantMatches:11 Anticipation:10',
        }
        expected = {f: {k: int(w) for k,w in (t.split(':') for t in row.split())}
                    for f,row in reference.items()}
        self.assertEqual(matchlab.PROFILE['profiles'], expected)
        self.assertNotEqual(matchlab.PROFILE['id'], matchlab.PROFILE['linear_id'])

    def test_workbook_and_weighted_smoothing(self):
        self.assertEqual(matchlab.isotonic([0, 6, 2, 8], [1, 1, 3, 1]), [0, 3, 3, 8])
        self.assertIsNone(matchlab.knots({'use_curve': True, 'home_delta': [1]*6}))
        for a, curve in matchlab.CURVES.items():
            self.assertEqual(curve, sorted(curve))
            self.assertEqual((curve[0],curve[-1]), (1,20))
            for level, value in zip(matchlab.LEVELS, curve):
                self.assertAlmostEqual(matchlab.effective(5*level, curve), value)
        work = matchlab.CURVES['WorkRate']
        self.assertEqual(work[4], work[5])
        self.assertGreater(work[1]-work[0], work[4]-work[1])
        jump = matchlab.CURVES['JumpingReach']
        self.assertGreater((jump[5]-jump[4])/4, (jump[1]-jump[0])/3)
        # Pressure home worksheet row 12, six win-rate differences from baseline.
        measured = [-.160234,-.048538,-.025146,0,.043275,.045029]
        self.assertEqual(matchlab.EVIDENCE['attributes']['Pressure']['home_delta'], measured)
        expected = 1+19*((measured[3]+measured[4])/2-measured[0])/(measured[-1]-measured[0])
        self.assertAlmostEqual(matchlab.effective(70, matchlab.CURVES['Pressure']), expected)
        self.assertEqual(matchlab.EVIDENCE['attributes']['Consistency']['nonbaseline_n'], 8513)
        for attr in ('Consistency','Heading','ImportantMatches'):
            self.assertNotIn(attr, matchlab.CURVES)

    def test_personality_reader_scale_and_gk_exemption(self):
        fm = engine.fm26
        data = bytearray(fm.RECORD_SIZE)
        data[fm.OFF_PERSON+fm.PERSON_ATTRIBUTES.index('Pressure')] = 12
        data[fm.OFF_ATTRIBUTES+fm.ATTRIBUTES.index('ImportantMatches')] = 61
        p = fm.parse_record(data)
        self.assertEqual((p.raw['Pressure'],p.raw['ImportantMatches']), (60,61))
        raw = player().raw | {'Pressure':p.raw['Pressure'], 'ImportantMatches':61}
        terms = {r['attribute']:r for r in matchlab.contributions(raw,'ST')}
        self.assertEqual(terms['Pressure']['level'], 12)
        self.assertEqual(terms['ImportantMatches']['level'], 12.2)
        self.assertAlmostEqual(sum(t['points'] for t in terms.values()),matchlab.score(raw,'ST'))
        for r in matchlab.contributions(raw,'GK'):
            self.assertEqual(r['level'],r['effective'])
        self.assertEqual(matchlab.score(raw,'GK'), matchlab.score(raw,'GK',linear=True))

    def test_ip_only_and_missing_data_across_services(self):
        p = player()
        p.positions = {'AML':15, 'WBL':1, 'GK':19}
        slot = ('Wing','W','WB',['AML'],'',0,0,0,0,['WBL'])
        # Important Matches is required by FB but not AM.
        del p.raw['ImportantMatches']
        second = (*slot[:9], ['GK'])
        self.assertTrue(selection.eligible(p, slot))
        self.assertTrue(selection.eligible(p, second))
        self.assertEqual(selection.fit(p, second), engine.meta_score(p,'AML'))
        self.assertEqual(selection.fit(p, slot),selection.fit(p, second))
        self.assertEqual(selection.explain(p,slot)['phases'][1]['familiarity'],1)
        self.assertIsNone(engine.meta_score(p,'WBL'))
        self.assertIsNone(selection.fit(p, world.position_slot('WBL')))
        del p.raw['Pressure']
        self.assertIsNone(selection.explain(p,slot)['fit'])
        self.assertFalse(selection.eligible(p,slot))
        self.assertEqual(matchlab.best(p.raw,p.positions),(None,None))

    def test_configurable_policy_cache_and_persistence(self):
        p = player()
        p.positions = {'ST':14,'GK':19}
        with tempfile.TemporaryDirectory() as tmp, patch.object(selection,'POLICY_PATH',Path(tmp)/'policy.json'), patch.object(selection,'MINIMUM',15):
            ranks = world.Rankings([p], datetime.date.today())
            slot = world.position_slot('ST')
            quality = selection.fit(p,slot)
            self.assertIsNone(ranks.summary(p,slot))
            selection.set_threshold(14)
            self.assertEqual(selection.load_threshold(),14)
            self.assertEqual(ranks.summary(p,slot)['rank'],1)
            self.assertEqual(selection.fit(p,slot),quality)
            self.assertFalse(selection.eligible(p,world.position_slot('GK')))
            for bad in (0,21,True,14.5):
                with self.assertRaises(ValueError):
                    selection.set_threshold(bad)
            self.assertEqual(selection.load_threshold(),14)

    def test_historical_scores_cannot_create_growth(self):
        p = player()
        before = {'model_version':'matchlab-13b-gd-v1','players':[{'key':'x','attributes':p.raw,'positions':p.positions,'meta':4}]}
        after = {'model_version':matchlab.PROFILE['id'],'players':[{**before['players'][0],'meta':99}]}
        row, = sessions.development(after,before)
        self.assertEqual(row['meta_development'],0)
        self.assertEqual(row['deltas']['meta'],0)
        before['players'][0]['attributes'] = {}
        row, = sessions.development(after,before)
        self.assertIsNone(row['meta_development'])
        old, = sessions.development(before,None)
        self.assertIsNone(old['meta'])
        self.assertEqual((old['historical_meta'],old['rating_model']),(4,'matchlab-13b-gd-v1'))


if __name__ == '__main__':
    unittest.main()
