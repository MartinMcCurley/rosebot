"""Selection, request isolation, shared budgets and durable history regressions."""
import concurrent.futures
import datetime
import itertools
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

    def test_winger_not_rejected_for_defensive_movement(self):
        p = player(1)
        report = selection.explain(p, WING)
        self.assertTrue(report['eligible'])
        self.assertTrue(report['warnings'])
        weak = selection.fit(p, WING)
        p.positions['WBL'] = 20
        self.assertGreater(selection.fit(p, WING), weak)
        self.assertGreater(weak, selection.fit(p, WING) * .85)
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
