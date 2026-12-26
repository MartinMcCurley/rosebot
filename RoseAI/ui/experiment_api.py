"""Small HTTP integration layer; no memory reads occur in the experiment runner."""
from copy import deepcopy
import time
import uuid

import experiment_inputs as inputs
from experiment_lab import Lab
import selection
import tactic_config

LAB = Lab()


def scope(q):
    return inputs.label(q.get('scope', ['Default career'])[0], 250)


def scenario_summary(record):
    summary = {k: v for k, v in record.items() if k not in ('scenario', 'catalog')}
    team = record['scenario']['teams'][0]
    summary['starters'] = [{'name': team['players'][index]['name'],
                            'position': team['phases'][0][slot]['position']}
                           for slot, index in enumerate(team['lineup'])]
    return summary


def get(path, query):
    if path == '/api/lab/status':
        return LAB.status()
    if path == '/api/lab/list':
        return {'scenarios': [scenario_summary(s) for s in LAB.store.list('scenario', scope(query))],
                'attributes': sorted(inputs.VISIBLE),
                'experiments': [LAB.summary(e) for e in LAB.store.list('experiment', scope(query))]}
    key = query.get('id', [''])[0]
    if path == '/api/lab/scenario':
        return LAB.store.get('scenario', key)
    if path == '/api/lab/experiment':
        return LAB.get(key, query.get('report') == ['1'])
    if path == '/api/lab/export':
        record = LAB.store.get('experiment', key)
        return {'schema': inputs.SCHEMA, 'plan': record['plan'], 'receipts': record['receipts'],
                'summary': LAB.get(key, True)}
    if path == '/api/lab/task':
        plan = LAB.store.get('experiment', key)['plan']
        task = next((t for t in plan['tasks'] if t['id'] == query.get('task', [''])[0]), None)
        if task is None:
            raise ValueError('Unknown task.')
        return {'task': task, 'request': {'scenario': task['scenario'], 'seeds': task['seeds'],
                                         'workers': 2, 'event_details': False}}
    if path == '/api/lab/save-status':
        return LAB.connector().request('/api/save/status' + ('?id=' + key if key else ''))
    raise ValueError('Unknown experiment endpoint.')


def replacements(data, rose):
    candidates = []
    all_scenarios = LAB.store.list('scenario', data['scope'])
    for item in data.get('replacements', []):
        donor = LAB.store.get('scenario', item['scenario_id'])
        if donor['scope'] != data['scope'] or not donor['verified']:
            raise ValueError('Verify the replacement source in this career first.')
        side = inputs.integer(item.get('side', 1), 0, 1, 'Replacement source side')
        roster = donor['scenario']['teams'][side]
        index = inputs.integer(item['index'], 0, roster.get('roster_size', len(roster['players']))-1, 'Replacement index')
        p = deepcopy(roster['players'][index])
        candidates.append({'player': p, 'cost': item.get('cost'),
                           'warnings': ['Replacement profile comes from ' + donor['name'] + '; verify its save date.']})
    for key in data.get('shortlist_keys', []):
        found = [p for p in rose.players if selection.player_key(p) == key]
        if len(found) != 1:
            raise ValueError('A shortlist player is missing or ambiguous in the current live save. Refresh him first.')
        player = found[0]
        templates = [p for s in all_scenarios if s['verified'] for t in s['scenario']['teams']
                     for p in t['players'][:t.get('roster_size', len(t['players']))] if p.get('source_uid') == player.uid]
        if not templates:
            raise ValueError(f'Import and verify a scenario containing {player.name} first: his native traits/physical profile must not be invented.')
        p = inputs.player_from_live(player, templates[0], rose.today())
        candidates.append({'player': p, 'cost': {'stored_fee': player.value or None, 'weekly_wage': player.wage},
            'warnings': ['Visible and hidden attributes refreshed live; traits and weight retain the imported save snapshot.',
                         'Stored fee and current wage do not establish a negotiable transfer cost.']})
    return candidates


def post(path, data, rose):
    if path == '/api/lab/settings':
        return LAB.settings(data)
    if path == '/api/lab/setup':
        return LAB.setup()
    if path == '/api/lab/import':
        return LAB.import_scenario(data)
    if path == '/api/lab/verify':
        return LAB.verify(data)
    if path == '/api/lab/plan':
        with rose.lock:
            candidates = replacements(data, rose) if data.get('kind') == 'replacement' else None
        return LAB.create(data, candidates)
    if path == '/api/lab/run':
        return LAB.start(data['id'], data.get('workers', 2))
    if path == '/api/lab/pause':
        return LAB.cancel(data['id'])
    if path == '/api/lab/import-results':
        return LAB.import_results(data['id'], data['task'], data['package'])
    if path == '/api/lab/refresh-roster':
        source = LAB.store.get('scenario', data['id'])
        record = deepcopy(source)
        changed = 0
        with rose.lock:
            if not rose.players:
                raise ValueError('Attach to the same save in Football Manager before refreshing the roster.')
            for team in record['scenario']['teams']:
                for i, p in enumerate(team['players'][:team.get('roster_size', len(team['players']))]):
                    candidates = [x for x in rose.players if x.uid == p.get('source_uid')]
                    if len(candidates) != 1:
                        raise ValueError(f'{p["name"]} has no unique live identity. No roster was changed.')
                    team['players'][i] = inputs.player_from_live(candidates[0], p, rose.today())
                    changed += 1
            record['source'] = {**record['source'], 'live_build': rose.build.name, 'live_date': str(rose.today()),
                'notice': 'Attributes refreshed live; traits and weight retain the original imported snapshot.'}
        record.update(id=uuid.uuid4().hex[:24], verified=False, name=source['name'][:105] + ' (refreshed)',
                      hash=inputs.digest(record['scenario']))
        LAB.store.put('scenario', record)
        return record
    if path == '/api/lab/apply-tactic':
        source = LAB.store.get('scenario', data['id'])
        if not source['verified']:
            raise ValueError('Review and verify this tactic first.')
        club = inputs.integer(data['club_uid'], 1, 2**32-1, 'Club UID')
        team = source['scenario']['teams'][0]
        positions = {p['id']: p for p in source['catalog']['positions']}
        config = {'id': 'imported_' + source['id'], 'name': source['name'][:100],
            'applies_to': {'game': 'FM27', 'club_uid': club}, 'source': 'Imported and verified; not live active tactic detection.',
            'native_tactic': deepcopy(team), 'import_provenance': source['source'], 'slots': []}
        for i in range(11):
            slot = {'id': f'S{i:02d}'}
            for name, phase in [('ip', 0), ('oop', 1)]:
                cell = team['phases'][phase][i]
                pos = positions[cell['position']]
                slot[name] = {'position': inputs.family(cell['position']), 'role': cell['role'][:32],
                              'x': pos['x'], 'y': 100-pos['y']}
            config['slots'].append(slot)
        tactic_config.save(config)
        return {'index': 'config:' + config['id'], 'name': config['name']}
    if path == '/api/lab/save-import':
        return LAB.connector().request('/api/save/import', {'path': data['path']})
    if path == '/api/lab/save-club':
        return LAB.connector().request('/api/save/club', {'id': data['id'], 'club_uid': data['club_uid']})
    if path == '/api/lab/save-load':
        connector = LAB.connector()
        value = connector.request('/api/save/load', {'id': data['id'], 'club_uid': data['club_uid'],
            'tactic_index': data['tactic_index'], 'scenario': connector.request('/api/defaults')})
        record = LAB.import_scenario({'scenario': value['scenario'], 'scope': data['scope'],
            'name': data.get('name', 'Saved career tactic'), 'filename': 'native save import'})
        record['source']['career_save'] = value['source']
        record['source']['notice'] = 'Saved tactic and roster; not confirmed active in FM. The initial opponent is the simulator example until you import a real opponent.'
        LAB.store.put('scenario', record)
        return record
    if path == '/api/lab/save-opponents':
        return LAB.connector().request('/api/save/opponents', {'id': data['id'], 'club_uid': data['club_uid']})
    if path == '/api/lab/save-opponent':
        base = LAB.store.get('scenario', data['base_id'])
        value = LAB.connector().request('/api/save/preview', {'id': data['id'], 'club_uid': data['club_uid'],
            'key': data['key'], 'scenario': base['scenario']})
        scenario = deepcopy(base['scenario'])
        scenario['teams'][1] = value['team']
        record = LAB.import_scenario({'scenario': scenario, 'scope': base['scope'],
            'name': base['scenario']['teams'][0]['name'] + ' vs ' + value['team']['name'], 'filename': 'saved opponent preview'})
        record['source']['career_save'] = base['source'].get('career_save')
        record['source']['opponent'] = value['source']
        record['source']['notice'] = 'Opponent uses a saved/coach-preference preview. Review the source; it is not a prediction of the next match’s tactical choices.'
        LAB.store.put('scenario', record)
        return record
    raise ValueError('Unknown experiment endpoint.')
