"""Experiment integrity and recovery tests; synthetic fixtures, no game required."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import engine
import experiment_inputs as inputs
import experiment_results as results
import experiment_api
import tactic_config
from experiment_lab import Connector, Lab, Store


IDENTITY = {'dll': 'a'*64, 'resources': 'b'*64, 'host': 'c'*64}
POSITIONS = ['GK', 'DL', 'DCL', 'DCR', 'DR', 'DM', 'MCL', 'MCR', 'AML', 'AMR', 'ST']


def fixture(name='Opponent', offset=100):
    teams = []
    for side, count in enumerate((23, 26)):
        players = [{'name': f'Player {side}-{i}', 'source_uid': side*1000+i+offset,
            'native_id': side*100+i, 'attributes': [20]*15 + [60+i%10]*54,
            'native_profile': {'current_ability': 100, 'traits_low': i, 'traits_high': 0,
                               **{key: 15 for key in inputs.PERSON}}} for i in range(count)]
        cells = [{'position': p, 'role': 'Forward', 'duty': '0', 'instructions': {str(i): 0 for i in range(17)},
                  'target_player': 255, 'target_position': 0} for p in POSITIONS]
        teams.append({'name': 'Club' if side == 0 else name, 'tactic_name': 'Test', 'players': players,
            'lineup': list(range(11)), 'phases': [deepcopy(cells), deepcopy(cells)],
            'instructions': {'1': 1}, 'mentality': 4, 'native_extra_team_bits': '0',
            'captains': [], 'takers': {'penalties': [10]},
            'setpieces': {'role_priorities': {'0': [10, count-1]}},
            'opposition': {'players': [{'press': 0} for _ in range(26 if side == 0 else 23)],
                           'positions': {p: {} for p in POSITIONS}}})
    return {'schema': 3, 'rules': 'game', 'fixture': 'bundled_match_pkm', 'teams': teams}


def record(scenario=None, ident='d'*24):
    scenario = scenario or fixture()
    return {'id': ident, 'name': 'Fixture', 'scope': 'Test', 'scenario': scenario, 'hash': inputs.digest(scenario),
            'verified': True, 'verified_at': 1, 'source': {'engine': {'actual_dll_sha256': 'a'*64,
                                                                  'resource_fingerprint': 'b'*64}}}


def plan(kind='attributes', **extra):
    options = {'name': 'Test', 'scope': 'Test', 'kind': kind, 'slots': [10], 'attributes': ['Pace'],
               'levels': [20], 'exploration': 2, 'validation': 2, 'venues': ['home', 'away']}
    options.update(extra)
    return inputs.build_plan([record()], options, fixture())


def export(task, delta=0):
    side = task['side']
    runs = []
    for seed in task['seeds']:
        xg = [1., 1.]
        xg[side] += delta
        runs.append({'seed': seed, 'variant': 'B', 'result': {'score': [1, 0], 'full_match_completed': True},
                     'statistics': {'teams': [{'xg': x} for x in xg]}})
    return {'summary': {'id': '123abc', 'status': 'complete', 'runs': runs, 'failures': []},
            'scenarios': {'B': task['scenario']}, 'provenance': {'seeds': task['seeds'],
                'native_dll_sha256': IDENTITY['dll'], 'engine_resource_fingerprint': IDENTITY['resources'],
                'host_sha256': IDENTITY['host']}}


class InputTests(unittest.TestCase):
    def test_source_is_not_modified_and_only_requested_attribute_changes(self):
        source = fixture(); before = deepcopy(source)
        p = inputs.build_plan([record(source)], {'name': 'Pace', 'kind': 'attributes', 'attributes': ['Pace'],
            'slots': [10], 'levels': [20], 'exploration': 2, 'validation': 2}, fixture())
        self.assertEqual(source, before)
        own = [t for t in p['tasks'] if t['context'].endswith('home') and t['stage'] == 'exploration']
        a, b = own[0]['scenario']['teams'][0], own[1]['scenario']['teams'][0]
        expected = deepcopy(a); expected['players'][10]['attributes'][inputs.ATTRIBUTES.index('Pace')] = 100
        self.assertEqual(expected, b)
        self.assertEqual(a['players'][10]['attributes'][39:41], before['teams'][0]['players'][10]['attributes'][39:41])
        self.assertEqual(a['players'][10]['native_profile']['traits_low'], 10)

    def test_seeds_are_disjoint_shared_and_bounded(self):
        p = plan()
        self.assertFalse(set(p['stages']['exploration']) & set(p['stages']['validation']))
        for t in p['tasks']:
            self.assertEqual(t['seeds'], p['stages'][t['stage']])
        with self.assertRaises(ValueError): plan(first_seed=2**32-2)
        with self.assertRaises(ValueError): plan(levels=[True])

    def test_away_preserves_players_and_remaps_carrier_ids(self):
        p = plan(); t = next(t for t in p['tasks'] if t['side'] == 1)
        own = t['scenario']['teams'][1]
        self.assertEqual(own['players'][0]['source_uid'], 100)
        self.assertEqual(own['players'][0]['native_id'], 100)
        self.assertEqual([x['roster_size'] for x in t['scenario']['teams']], [23, 23])
        self.assertEqual(t['scenario']['teams'][0]['setpieces']['role_priorities']['0'], [10])
        self.assertEqual(own['players'][0]['native_profile']['morale'], 20)

    def test_model_lineups_preserve_roster_and_ineligible_holes_fail(self):
        p = plan('selection')
        self.assertEqual(len(p['variants']), 3)
        for task in p['tasks']:
            team = task['scenario']['teams'][task['side']]
            self.assertEqual(len(set(team['lineup'])), 11)
            self.assertEqual(team['players'][0]['attributes'], fixture()['teams'][0]['players'][0]['attributes'])
        team = fixture()['teams'][0]; team['roster_size'] = 23
        for player in team['players']: player['attributes'][:15] = [0]*15
        with self.assertRaises(ValueError): inputs.model_lineup(team, 'grf')

    def test_familiarity_changes_no_ability_attributes(self):
        p = plan('familiarity', position='DC', levels=[1, 15])
        t = next(t for t in p['tasks'] if t['variant'] != 'baseline' and t['side'] == 0)
        self.assertEqual(t['scenario']['teams'][0]['players'][10]['attributes'][15:], fixture()['teams'][0]['players'][10]['attributes'][15:])

    def test_require_verified_identical_baselines_and_complete_attributes(self):
        r = record(); r['verified'] = False
        with self.assertRaises(ValueError): inputs.build_plan([r], {'kind': 'selection'}, fixture())
        r = record(); r['scenario']['teams'][0]['players'][0]['attributes'].pop()
        with self.assertRaises(ValueError): inputs.scenario3(r['scenario'])
        other = record(ident='e'*24); other['scenario']['teams'][0]['mentality'] = 5
        with self.assertRaises(ValueError): inputs.build_plan([record(), other], {'kind': 'selection'}, fixture())

    def test_replacement_retains_own_profile_and_fixed_other_players(self):
        source = fixture(); candidate = deepcopy(source['teams'][1]['players'][5])
        p = inputs.build_plan([record()], {'kind': 'replacement', 'slot': 10, 'name': 'Sign'}, fixture(), [{'player': candidate}])
        t = next(t for t in p['tasks'] if t['variant'] != 'baseline' and t['side'] == 0)
        team = t['scenario']['teams'][0]
        self.assertEqual(team['players'][10]['source_uid'], candidate['source_uid'])
        self.assertEqual(team['players'][10]['native_profile']['traits_low'], candidate['native_profile']['traits_low'])
        self.assertEqual(team['players'][9]['attributes'], source['teams'][0]['players'][9]['attributes'])

    def test_duplicate_replacements_are_rejected(self):
        candidate = {'player': fixture()['teams'][1]['players'][5]}
        with self.assertRaisesRegex(ValueError, 'only once'):
            inputs.build_plan([record()], {'kind': 'replacement'}, fixture(), [candidate, candidate])

    def test_schema_four_roundtrip_fills_phase_instruction_keys(self):
        s = fixture(); expected = deepcopy(s); s['schema'] = 4
        for t in s['teams']:
            instructions = t.pop('instructions'); phases = t.pop('phases')
            t['phase_plans'] = [{'phase': name, 'team_instructions': instructions if i == 0 else {}, 'assignments': phases[i]}
                               for i, name in enumerate(('in_possession', 'out_of_possession'))]
        self.assertEqual(inputs.scenario3(s), expected)


class ResultTests(unittest.TestCase):
    def test_support_requires_effect_threshold_and_complete_validation(self):
        p = plan(exploration=30, validation=30, minimum_effect=.2)
        receipts = {t['id']: results.ingest(t, export(t, .5 if t['variant'] != 'baseline' else 0)) for t in p['tasks']}
        report = results.report(p, receipts)
        self.assertEqual(report['rows'][0]['evidence'], 'supported in tested setup')
        self.assertEqual(report['absolute'][0]['n'], 60)
        self.assertEqual(sum(report['absolute'][0][k] for k in ('wins', 'draws', 'losses')), 60)
        p['minimum_effect'] = .6
        self.assertEqual(results.report(p, receipts)['rows'][0]['evidence'], 'inconclusive')

    def test_unrelated_seed_scenario_engine_and_duplicate_are_rejected(self):
        t = plan()['tasks'][0]
        for mutation in ('seed', 'scenario', 'engine', 'duplicate'):
            package = deepcopy(export(t))
            if mutation == 'seed': package['provenance']['seeds'] = [99]
            if mutation == 'scenario': package['scenarios']['B']['teams'][0]['mentality'] = 7
            if mutation == 'engine': package['provenance']['host_sha256'] = 'f'*64
            if mutation == 'duplicate': package['summary']['runs'].append(package['summary']['runs'][0])
            with self.assertRaises(ValueError, msg=mutation): results.ingest(t, package, IDENTITY)

    def test_invalid_matches_are_counted_not_averaged(self):
        t = plan()['tasks'][0]; package = export(t)
        package['summary']['runs'][0]['result']['full_match_completed'] = False
        receipt = results.ingest(t, package)
        self.assertEqual(len(receipt['runs']), 1)
        self.assertEqual(len(receipt['rejected']), 1)
        self.assertEqual(len(receipt['missing']), 1)

    def test_away_orientation_points_and_xg(self):
        task = next(t for t in plan()['tasks'] if t['side'] == 1)
        receipt = results.ingest(task, export(task, .5))
        self.assertEqual(receipt['runs'][0]['points'], 0)
        self.assertEqual(receipt['runs'][0]['goal_difference'], -1)
        self.assertEqual(receipt['runs'][0]['xg_difference'], .5)

    def test_sample_size_and_incomplete_clusters_cannot_be_supported(self):
        p = plan()
        receipts = {t['id']: results.ingest(t, export(t, .5 if t['variant'] != 'baseline' else 0)) for t in p['tasks']}
        r = results.report(p, receipts)
        self.assertEqual(r['rows'][0]['validation']['n'], 2)  # not 4 venue observations
        self.assertNotEqual(r['rows'][0]['evidence'], 'supported in tested setup')
        t = next(t for t in p['tasks'] if t['stage'] == 'validation')
        receipts[t['id']]['runs'].pop()
        r = results.report(p, receipts)
        self.assertEqual(r['rows'][0]['validation']['n'], 1)
        self.assertEqual(r['rows'][0]['evidence'], 'incomplete')

    def test_family_interval_widens_and_validation_drives_conclusion(self):
        samples = [0, .1, -.3, .2, .5]*8
        single, family = results.interval(samples, 1, 10), results.interval(samples, 10, 10)
        self.assertLessEqual(family['lower'], single['lower'])
        self.assertGreaterEqual(family['upper'], single['upper'])
        p = plan(exploration=30, validation=30)
        receipts = {t['id']: results.ingest(t, export(t, (1 if t['stage'] == 'exploration' else -.5)
                    if t['variant'] != 'baseline' else 0)) for t in p['tasks']}
        self.assertEqual(results.report(p, receipts)['rows'][0]['evidence'], 'worse in tested setup')


class FakeConnector:
    url = 'http://127.0.0.1:18765'
    def __init__(self, tasks):
        self.tasks = tasks; self.jobs = {}; self.submissions = 0
    def ready(self):
        return {'engine_compatibility': {'actual_dll_sha256': 'a'*64, 'resource_fingerprint': 'b'*64, 'adapter_version': 'test'}}
    def request(self, path, data=None):
        if path == '/api/jobs?brief=1': return list(self.jobs.values())
        if path == '/api/run':
            self.submissions += 1; key = str(self.submissions)
            task = next(t for t in self.tasks if t['scenario_hash'] == inputs.digest(data['scenario']) and t['seeds'] == data['seeds'])
            self.jobs[key] = {'id': key, 'name': data['name'], 'status': 'complete', 'completed': len(task['seeds']), 'total': len(task['seeds']), 'task': task}
            return {'id': key}
        key = path.split('/')[3]; job = self.jobs[key]
        return export(job['task']) if path.endswith('/export') else job


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name)/'lab.sqlite3')
    def tearDown(self): self.temp.cleanup()

    def test_restart_recovers_completed_native_job_without_resubmission(self):
        p = plan(); p.pop('hash'); p['engine'] = {'actual_dll_sha256': 'a'*64, 'resource_fingerprint': 'b'*64, 'adapter_version': 'test'}; p['hash'] = inputs.digest(p)
        fake = FakeConnector(p['tasks']); first = p['tasks'][0]
        key = 'f'*24
        fake.request('/api/run', {'scenario': first['scenario'], 'seeds': first['seeds'], 'name': 'Rosebot '+key+' '+first['id']})
        self.store.put('experiment', {'id': key, 'scope': 'Test', 'created': 1, 'plan': p, 'status': 'running',
            'jobs': {}, 'receipts': {}, 'identity': None, 'error': None, 'connector_url': fake.url})
        lab = Lab(self.store, lambda url: fake); lab.url = fake.url
        lab.start(key); lab.thread.join(timeout=10)
        self.assertFalse(lab.thread.is_alive())
        self.assertEqual(lab.get(key)['status'], 'complete')
        self.assertEqual(fake.submissions, len(p['tasks']))
        lab.start(key); lab.thread.join(timeout=10)
        self.assertEqual(fake.submissions, len(p['tasks']))

    def test_loopback_and_path_guards(self):
        for url in ('https://127.0.0.1:18765', 'http://evil.test:18765', 'http://127.0.0.1:18765/secret', 'http://u:p@localhost:18765'):
            with self.assertRaises(ValueError): Connector(url)
        with self.assertRaises(ValueError): self.store.get('scenario', '../outside')

    def test_imported_club_shape_keeps_full_tactic_and_scope(self):
        source = record()
        source['catalog'] = {'positions': [{'id': p, 'x': 50, 'y': 10+i*5} for i,p in enumerate(POSITIONS)]}
        self.store.put('scenario', source)
        lab = Lab(self.store)
        with patch.object(experiment_api, 'LAB', lab), patch.object(tactic_config, 'DIRECTORY', Path(self.temp.name)):
            value = experiment_api.post('/api/lab/apply-tactic', {'id': source['id'], 'club_uid': 1570}, None)
            import json
            saved = json.loads((Path(self.temp.name)/(value['index'].removeprefix('config:')+'.json')).read_text())
        self.assertEqual(saved['applies_to'], {'game': 'FM27', 'club_uid': 1570})
        self.assertEqual(saved['native_tactic'], source['scenario']['teams'][0])
        self.assertEqual(len(tactic_config.validate(saved)), 11)

    def test_pause_retains_partial_receipt_and_resume_uses_existing_job(self):
        class CancellingConnector(FakeConnector):
            resumes = 0
            def request(self, path, data=None):
                if path == '/api/cancel':
                    self.jobs[data['id']]['status'] = 'cancelled'
                    return {}
                if path == '/api/resume':
                    self.resumes += 1
                    self.jobs[data['id']]['status'] = 'complete'
                    return {}
                value = super().request(path, data)
                if path == '/api/run' and self.submissions == 1:
                    self.jobs[value['id']]['status'] = 'running'
                    lab.cancel(key)
                if path.endswith('/export') and self.jobs[path.split('/')[3]]['status'] == 'cancelled':
                    value['summary']['runs'] = value['summary']['runs'][:1]
                return value
        p = plan(); p.pop('hash'); p['engine'] = {'actual_dll_sha256': 'a'*64, 'resource_fingerprint': 'b'*64, 'adapter_version': 'test'}; p['hash'] = inputs.digest(p)
        key = 'e'*24
        fake = CancellingConnector(p['tasks'])
        self.store.put('experiment', {'id': key, 'scope': 'Test', 'created': 1, 'plan': p, 'status': 'planned',
            'jobs': {}, 'receipts': {}, 'identity': None, 'error': None, 'connector_url': fake.url})
        lab = Lab(self.store, lambda url: fake); lab.url = fake.url
        lab.start(key); lab.thread.join(timeout=10)
        self.assertEqual(lab.get(key)['status'], 'paused')
        self.assertEqual(lab.get(key)['valid_matches'], 1)
        lab.start(key); lab.thread.join(timeout=10)
        self.assertEqual(lab.get(key)['status'], 'complete')
        self.assertEqual(fake.submissions, len(p['tasks']))
        self.assertEqual(fake.resumes, 1)
        first = p['tasks'][0]
        conflict = export(first, .2)
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            lab.import_results(key, first['id'], conflict)
        changed = self.store.get('experiment', key)
        changed['plan']['tasks'][0]['seeds'][0] += 1
        self.store.put('experiment', changed)
        with self.assertRaisesRegex(ValueError, 'modified'):
            lab.start(key)


if __name__ == '__main__':
    unittest.main()
