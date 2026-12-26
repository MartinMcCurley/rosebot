"""Selection, request isolation, shared budgets and durable history regressions."""
import concurrent.futures
import datetime
import itertools
import math
from pathlib import Path
import random
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import manager
import selection
import planning
import history
import world


def player(n, positions=None):
    raw = {a: 60 for a in engine.fm26.ATTRIBUTES + engine.fm26.PERSON_ATTRIBUTES}
    return SimpleNamespace(uid=n, address=n, name=f'Player {n}', full_name=f'Player {n}',
                           dob=datetime.date(2004, 1, 1), ca=100, pa=150, club='RAN',
                           positions=positions or {'AML': 20, 'WBL': 1}, raw=raw,
                           attributes={a: 12 for a in raw})


WING = ('AML', 'W', 'WB', ['AML'], 'Winger', 10, 76, 10, 40, ['WBL'])


class SelectionTests(unittest.TestCase):
    def test_billericay_amcr_accepts_a_natural_partner_in_either_phase(self):
        import json
        import tactic_config
        preset = json.loads((tactic_config.DIRECTORY / 'fm27_billericay.json').read_text())
        slots = {s[0]: s for s in tactic_config.validate(preset)}
        slot = slots['AMCR']
        for amc, st, expected in ((5, 20, True), (20, 5, True), (4, 20, False),
                                  (20, 4, False), (5, 19, False), (19, 5, False),
                                  (14, 10, True), (18, 13, True), (13, 19, False)):
            with self.subTest(amc=amc, st=st):
                p = player(1, {'AMC': amc, 'ST': st})
                self.assertEqual(selection.eligible(p, slot, threshold=14), expected)
                self.assertEqual(selection.explain(p, slot, threshold=14)['eligible'], expected)
        striker = player(1, {'AMC': 5, 'ST': 20})
        self.assertFalse(selection.eligible(striker, slots['AMCL'], threshold=14))
        self.assertEqual(selection.assign([striker], [slot], pins={'AMCR': selection.player_key(striker)}), {'AMCR': striker})
        ranks = world.Rankings([striker], datetime.date(2027, 8, 1))
        self.assertFalse(ranks.board(slot[:12])[0])
        self.assertTrue(ranks.board(slot)[0])
        self.assertEqual(selection.eligible_fit(striker, slot), engine.matchlab.score(striker.raw, 'AMC'))
        striker.raw = {}
        self.assertFalse(selection.eligible(striker, slot))

    def test_billericay_foot_rules_apply_to_both_choices_and_pins(self):
        import json
        import tactic_config
        preset = json.loads((tactic_config.DIRECTORY / 'fm27_billericay.json').read_text())
        shape = tactic_config.validate(preset)
        rules = {s[0]: selection.required_foot(s) for s in shape if selection.required_foot(s)}
        self.assertEqual(rules, {'WBL': 'left', 'DCR': 'right', 'AMR': 'right'})
        for slot in (s for s in shape if s[0] in rules):
            foot = rules[slot[0]]
            left, right = (100, 50) if foot == 'left' else (50, 100)
            pool = [player(i, {pos: 20 for pos in selection.phases(slot)}) for i in range(1, 5)]
            for p, (l, r) in zip(pool, [(right, left), (left, right), (100, 100), (100, 0)]):
                p.raw.update(LeftFoot=l, RightFoot=r)
            chart, used = manager.depth_chart(pool, shape=[slot])
            self.assertEqual(used, {pool[1].address, pool[2].address})
            self.assertEqual(len(chart[slot[0]]), 2)
            for p in pool:
                self.assertEqual(selection.explain(p, slot)['eligible'], p.address in used)
            with self.assertRaisesRegex(ValueError, foot + '-footed'):
                selection.assign(pool, [slot], pins={slot[0]: selection.player_key(pool[0])})
            ranks = world.Rankings(pool, datetime.date(2027, 6, 1))
            self.assertEqual(len(ranks.board(slot)[0]), 2)
            self.assertEqual(len(ranks.board(slot[:10])[0]), 4)

    def test_billericay_dcr_requires_dr_for_both_choices_and_pins(self):
        import json
        import tactic_config
        preset = json.loads((tactic_config.DIRECTORY / 'fm27_billericay.json').read_text())
        slot = next(s for s in tactic_config.validate(preset) if s[0] == 'DCR')
        pool = [player(n, {'DC': 20, 'DR': fam}) for n, fam in enumerate((0, 9, 10, 20), 1)]
        del pool[0].positions['DR']
        chart, used = manager.depth_chart(pool, shape=[slot])
        self.assertEqual(used, {3, 4})
        self.assertEqual(len(chart['DCR']), 2)
        for p in pool:
            self.assertEqual(selection.explain(p, slot)['eligible'], p.address in used)
        with self.assertRaisesRegex(ValueError, 'DR is 9/20'):
            selection.assign(pool, [slot], pins={'DCR': selection.player_key(pool[1])})
        ranks = world.Rankings(pool, datetime.date(2027, 6, 1))
        self.assertEqual(len(ranks.board(slot[:11])[0]), 4)
        self.assertEqual(len(ranks.board(slot)[0]), 2)

    def test_exact_assignment_matches_exhaustive_optimum(self):
        rng = random.Random(17)
        for n in range(1, 5):
            for _ in range(15):
                matrix = [[rng.randrange(-10, 100) for _ in range(n + 2)] for _ in range(n)]
                result = selection.maximum_assignment(matrix)
                expected = max(sum(matrix[i][j] for i, j in enumerate(perm)) for perm in itertools.permutations(range(n + 2), n))
                self.assertEqual(sum(matrix[i][j] for i, j in enumerate(result)), expected)
                self.assertEqual(len(set(result)), n)

    def test_assignment_beats_greedy(self):
        self.assertEqual(selection.maximum_assignment([[100, 99], [98, 0]]), [1, 0])

    def test_rangers_shadow_striker_ties_and_full_precision(self):
        import json
        import tactic_config
        preset = json.loads((tactic_config.DIRECTORY / 'fm27_rangers.json').read_text())
        slots = {s[0]: s for s in tactic_config.validate(preset)}
        ss, left = slots['AMC'], slots['AMCL']
        a, b = [player(n, {'AMC': 20, 'ST': fam}) for n, fam in ((1, 20), (2, 10))]
        # The two midfield roles use the same profile. Swapping them keeps total IP Meta.
        a.raw['Pace'] = 50
        self.assertGreater(selection.fit(b, ss), selection.fit(a, ss))
        self.assertEqual(selection.assign([a, b], [left, ss]), {'AMCL': b, 'AMC': a})
        b.positions['ST'] = 20
        self.assertIs(selection.assign([a, b], [left, ss])['AMC'], b)
        self.assertIs(selection.assign([a, b], [left, ss], pins={'AMCL': selection.player_key(b)})['AMC'], a)
        report = selection.explain(b, ss)
        self.assertEqual(report['phases'][1]['striker_meta'], engine.meta_score(b, 'ST'))
        self.assertNotIn('striker_meta', selection.explain(b, left)['phases'][1])
        a.raw['Pace'] = b.raw['Pace'] - 1e-11
        b.positions['ST'] = 10
        self.assertEqual(format(selection.fit(a, ss), '.1f'), format(selection.fit(b, ss), '.1f'))
        self.assertIs(selection.assign([a, b], [ss])['AMC'], b)

    def test_rangers_uses_its_own_phase_changes_and_foot_rules(self):
        import json
        import tactic_config
        preset = json.loads((tactic_config.DIRECTORY / 'fm27_rangers.json').read_text())
        slots = {s[0]: s for s in tactic_config.validate(preset)}
        self.assertEqual({k: selection.required_foot(s) for k, s in slots.items()
                          if selection.required_foot(s)}, {'WBL': 'left', 'DCR': 'right'})
        self.assertEqual({k: selection.phases(s)[1] for k, s in slots.items()
                          if selection.minimum_oop_familiarity(s)}, {'WBR': 'DR', 'AMC': 'ST'})
        for key in ('WBR', 'AMC'):
            ip, oop = selection.phases(slots[key])
            pool = [player(n, {ip: 20, oop: familiarity}) for n, familiarity in enumerate((9, 10, 12), 1)]
            chart, used = manager.depth_chart(pool, shape=[slots[key]])
            self.assertEqual(used, {2, 3})
            self.assertEqual(len(chart[key]), 2)

    def test_winger_not_rejected_for_defensive_movement(self):
        p = player(1)
        report = selection.explain(p, WING)
        self.assertTrue(report['eligible'])
        self.assertTrue(report['warnings'])
        weak = selection.fit(p, WING)
        p.positions['WBL'] = 20
        self.assertEqual(selection.fit(p, WING), weak)
        p.positions['AML'] = 1
        self.assertFalse(selection.eligible(p, WING))

    def test_missing_attributes_are_not_invented(self):
        p = player(1); p.raw = {}
        self.assertFalse(selection.eligible(p, WING))
        self.assertFalse(selection.eligible(p, WING, model='role'))

    def test_role_model_is_distinct_without_changing_grf(self):
        p = player(1)
        original = engine.meta_score(p, 'AML')
        report = selection.explain(p, WING, 'role')
        self.assertEqual(report['phases'][0]['profile'], 'Winger')
        self.assertEqual(report['phases'][1]['profile'], 'Wing-back')
        self.assertEqual(engine.meta_score(p, 'AML'), original)

    def test_pins_exclusions_and_duplicate_pins(self):
        a, b = player(1), player(2)
        key = selection.player_key(b)
        self.assertIs(selection.assign([a, b], [WING], pins={'AML': key})['AML'], b)
        self.assertIs(selection.assign([a, b], [WING], excluded=[key])['AML'], a)
        with self.assertRaises(ValueError):
            selection.assign([a, b], [WING], pins={'AML': key}, excluded=[key])
        other = ('AMR', *WING[1:])
        with self.assertRaises(ValueError):
            selection.assign([a, b], [WING, other], pins={'AML': key, 'AMR': key})

    def test_backup_reservation_and_unfillable_starter(self):
        a, b = player(1), player(2)
        chart, used = manager.depth_chart([a, b], shape=[WING], controls={'backups': {'AML': selection.player_key(a)}})
        self.assertIs(chart['AML'][0][0], b)
        self.assertIs(chart['AML'][1][0], a)
        with self.assertRaises(ValueError):
            manager.depth_chart([a], shape=[WING], controls={'backups': {'AML': selection.player_key(a)}})

    def test_board_scores_all_three_choices_at_the_assigned_position(self):
        choices = [player(n, {'GK': 20, 'AML': 15}) for n in (1, 2, 3)]
        for p in choices:
            p.raw['Reflexes'] = 99
            p.wage, p.value, p.natural_positions = 100, 500, ['GK']
        chart = {'AML': [(p, selection.fit(p, WING)) for p in choices[:2]]}
        ranks = world.Rankings(choices, datetime.date.today())
        slot, = manager.shape_xi([WING], chart, {'AML': (choices[2], 140)}, lambda p: 20, ranks)
        for p, row in zip(choices, slot['choices']):
            self.assertEqual((row['addr'], row['ca'], row['pa']), (hex(p.address), p.ca, p.pa))
            self.assertEqual(row['meta'], ranks.slot_score(selection.fit(p, WING), WING))
            potential = selection.matchlab.potential_score(p.raw, 'AML', p.ca, p.pa, 20)
            self.assertEqual(row['pitch_potential_meta'], ranks.slot_score(potential, WING))
            self.assertEqual(row['familiarity'], {'AML': 15, 'WBL': 0})
            self.assertEqual(row['meta'], 99)
            self.assertGreater(row['pitch_potential_meta'], 99)
        empty, = manager.shape_xi([WING], {'AML': []}, {}, lambda p: 20, ranks)
        self.assertEqual(empty['choices'], [None, None, None])

    def test_pitch_potential_meta_projects_key_and_preferred_role_attributes(self):
        slot = ('ST', 'P', 'CF', ['ST'], 'Poacher', 50, 80, 50, 70, ['ST'],
                None, 0, None, .2, 'left')
        p = player(1, {'ST': 20})
        p.raw.update(LeftFoot=90, RightFoot=99, OffTheBall=32)
        age = 20
        gain = 25 * 7 / 9 * math.exp(-50 / 70)
        weights = selection.ROLE_WEIGHTS['P']
        expected = sum(w * min(100, p.raw[a] + gain) for a, w in weights.items()) / sum(weights.values())
        self.assertAlmostEqual(selection.potential_fit(p, slot, age), expected)
        levels = selection.role_projections(p, [slot, slot], age)['P']
        self.assertEqual(set(levels), set(weights))
        self.assertAlmostEqual(5 * sum(levels[k] * w for k, w in weights.items()) / sum(weights.values()), expected)
        self.assertEqual(selection.potential_fit(p, slot, 27), selection.fit(p, slot))
        p.pa = p.ca
        self.assertEqual(selection.potential_fit(p, slot, age), selection.fit(p, slot))
        p.pa = 0
        self.assertIsNone(selection.potential_fit(p, slot, age))
        p.pa = 150
        del p.raw['OffTheBall']
        self.assertIsNone(selection.potential_fit(p, slot, age))
        self.assertEqual(selection.role_projections(p, [slot], age), {})

    def test_retained_third_keeper_must_qualify_as_a_prospect(self):
        keepers = [player(n, {'GK': 20}) for n in (1, 2, 3)]
        slot = manager.ROSE_SHAPE[0]
        chart = {slot[0]: [(p, 60) for p in keepers]}
        used = {p.address for p in keepers}
        def prospect():
            return manager.prospect_for(slot, keepers, chart, used, lambda p: 20,
                                        lambda ca, pa, age: pa)[0]
        self.assertIsNone(prospect())
        keepers[2].pa = 170
        self.assertIs(prospect(), keepers[2])

    def test_context_isolated_and_restored_after_errors(self):
        barrier = threading.Barrier(2)
        original = list(manager.SHAPE)
        def run(*args):
            barrier.wait(timeout=5)
            return manager._CURRENT_MODEL.get()
        with patch.object(manager, '_analyse', side_effect=run):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                futures = [pool.submit(manager.analyse, None, 1, model=m) for m in ('grf', 'role')]
                self.assertEqual([f.result() for f in futures], ['grf', 'role'])
        self.assertEqual(manager.SHAPE, original)
        self.assertEqual(manager._CURRENT_MODEL.get(), 'matchlab')
        with patch.object(manager, '_analyse', side_effect=ValueError('failure')):
            with self.assertRaises(ValueError):
                manager.analyse(None, 1, model='role')
        self.assertEqual(manager._CURRENT_MODEL.get(), 'matchlab')

    def test_world_boards_partition_models(self):
        p = player(1)
        ranks = world.Rankings([p], datetime.date(2026, 7, 3))
        self.assertEqual(ranks.summary(p, WING)['rank'], 1)
        self.assertEqual(ranks.summary(p, WING, model='role')['metric'], 'Role fit')
        self.assertEqual(len(ranks.boards), 2)


class PlanTests(unittest.TestCase):
    budget = {'transfer_budget': 100, 'wage_headroom': 10}
    def test_departure_must_cover_existing_wage_deficit(self):
        budget = {'transfer_budget': 0, 'wage_headroom': -8000}
        move = {'key': 'a', 'kind': 'sell', 'fee': 10000, 'wage': 5000}
        plan = planning.evaluate([move], budget, include_sales=True)
        self.assertEqual(plan['remaining_wage'], -3000)
        self.assertEqual(plan['status'], 'over budget')

    def test_individually_affordable_moves_exceed_shared_budget(self):
        moves = [{'key': str(i), 'kind': 'buy', 'fee': 60, 'wage': 6} for i in range(2)]
        self.assertEqual(planning.evaluate(moves, self.budget)['status'], 'over budget')

    def test_sales_only_count_when_explicitly_enabled(self):
        moves = [{'key': 'a', 'kind': 'buy', 'fee': 120, 'wage': 12}, {'key': 'b', 'kind': 'sell', 'fee': 50, 'wage': 5}]
        self.assertEqual(planning.evaluate(moves, self.budget)['status'], 'over budget')
        result = planning.evaluate(moves, self.budget, True)
        self.assertEqual(result['status'], 'within budget'); self.assertTrue(result['conditional'])

    def test_unknown_zero_and_invalid_costs(self):
        move = {'key': 'a', 'kind': 'loan-in', 'fee': None, 'wage': 0}
        self.assertEqual(planning.evaluate([move], self.budget)['status'], 'unknown')
        move['fee'] = 0
        self.assertEqual(planning.evaluate([move], self.budget)['status'], 'within budget')
        self.assertEqual(planning.evaluate([move], None)['status'], 'unknown')
        for invalid in (-1, float('nan'), float('inf')):
            move['fee'] = invalid
            with self.assertRaises(ValueError): planning.evaluate([move], self.budget)

    def test_no_double_counting_and_reserve(self):
        move = {'key': 'a', 'kind': 'buy', 'fee': 90, 'wage': 1}
        with self.assertRaises(ValueError): planning.evaluate([move, move], self.budget)
        self.assertEqual(planning.evaluate([move], self.budget, reserve=20)['status'], 'over budget')


class HistoryTests(unittest.TestCase):
    def test_dedup_scope_deltas_and_retention(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'history.sqlite3'
            a = {'key': 'a', 'name': 'Gassama', 'ca': 120, 'value': 100, 'attributes': {'Pace': 75}}
            first = history.record('career-a', 1, '2026-07-03', [a], ['Review wing'], path)
            self.assertTrue(first['baseline'])
            self.assertEqual(len(history.record('career-a', 1, '2026-07-03', [a], [], path)['snapshots']), 1)
            b = {**a, 'ca': 121, 'attributes': {'Pace': 76}}
            result = history.record('career-a', 2, '2026-07-10', [b], ['Review wing', 'Renew contract'], path)
            self.assertEqual(result['changes'][0]['changes']['ca'], {'before': 120, 'after': 121})
            self.assertEqual(result['new_recommendations'], ['Renew contract'])
            self.assertTrue(history.record('career-b', 1, '2026-07-10', [b], [], path)['baseline'])
            for stamp in range(3, 35): result = history.record('career-a', stamp, '2026-08-01', [b], [], path)
            self.assertEqual(len(result['snapshots']), 30)

    def test_stable_player_identity_survives_address_change(self):
        p = player(1); key = selection.player_key(p); p.address = 999
        self.assertEqual(selection.player_key(p), key)


if __name__ == '__main__':
    unittest.main()
