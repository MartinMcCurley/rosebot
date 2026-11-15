"""Immutable match inputs and controlled interventions; never writes to FM."""
from copy import deepcopy
import hashlib
import json
import math
from types import SimpleNamespace

import fm26
import selection

SCHEMA = 'rosebot-experiment-v1'
CONTROLLED_START = {'condition': 10000, 'sharpness': 10000,
                   'sharpness_secondary': 10000, 'fatigue_raw': 0,
                   'team_cohesion': 80, 'club_cohesion': 100, 'morale': 20}
ATTRIBUTES = list(fm26.POSITIONS) + list(fm26.ATTRIBUTES)
VISIBLE = [a for a in fm26.ATTRIBUTES if a not in fm26.HIDDEN | fm26.FEET]
PERSON = {a.lower(): a for a in fm26.PERSON_ATTRIBUTES if a != 'Controversy'}
MAX_MATCHES = 100000


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{label} must be an integer from {low} to {high}.')
    return value


def label(value, maximum=120):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f'Enter a name of 1–{maximum} characters.')
    return value.strip()


def check_catalog(catalog):
    names = [a['name'] for a in sorted(catalog['attributes'], key=lambda a: a['id'])]
    aliases = {'UnusedSweeper': 'SW', 'FreeKickTaking': 'FreeKicks'}
    if [aliases.get(n, n) for n in names] != ATTRIBUTES:
        raise ValueError('The simulator attribute layout differs from Rosebot. Update the adapter first.')


def scenario3(value):
    """Accept full native scenarios, including the phase-plan JSON export."""
    data = deepcopy(value)
    if not isinstance(data, dict) or data.get('schema') not in (3, 4):
        raise ValueError('Import a complete Tactics Lab scenario JSON (schema 3 or 4).')
    if data.get('fixture') != 'bundled_match_pkm' or data.get('rules') not in ('game', 'lab'):
        raise ValueError('Unsupported match fixture or role policy.')
    if any(data.get(k) for k in ('native_generation', 'experimental_execution')):
        raise ValueError('Use fixed tactics without experimental execution or AI regeneration for these comparisons.')
    if data.get('away_tactic_pool', {}).get('enabled'):
        raise ValueError('Import fixed opponents. A randomized or uniform opponent pool changes the comparison.')
    data.pop('away_tactic_pool', None)
    teams = data.get('teams')
    if not isinstance(teams, list) or len(teams) != 2:
        raise ValueError('A full scenario needs both teams and their players.')
    for team in teams:
        if data['schema'] == 4:
            plans = team.pop('phase_plans')
            if [p['phase'] for p in plans] != ['in_possession', 'out_of_possession']:
                raise ValueError('Possession phases are missing or reversed.')
            team['instructions'] = {k: v for p in plans for k, v in p['team_instructions'].items()}
            team['phases'] = [p['assignments'] for p in plans]
            for cells in team['phases']:
                for cell in cells:
                    cell['instructions'] = {**{str(i): 0 for i in range(17)}, **cell['instructions']}
        label(team.get('name'))
        players = team.get('players')
        if not isinstance(players, list) or not 11 <= len(players) <= 26:
            raise ValueError('Each team needs 11–26 complete player records.')
        for p in players:
            label(p.get('name'))
            values = p.get('attributes')
            if not isinstance(values, list) or len(values) != 69:
                raise ValueError('Each player needs all 69 native attributes, including hidden attributes and feet.')
            for i, v in enumerate(values):
                integer(v, 0 if i < 15 else 1, 20 if i < 15 else 100, ATTRIBUTES[i])
            if not isinstance(p.get('native_profile', {}), dict):
                raise ValueError('Player profile must be an object.')
        count = integer(team.get('roster_size', len(players)), 11, len(players), 'Roster size')
        lineup = team.get('lineup', [])
        if len(lineup) != 11 or len(set(lineup)) != 11:
            raise ValueError('Select eleven distinct starters.')
        for index in lineup:
            integer(index, 0, count - 1, 'Starter roster index')
        phases = team.get('phases', [])
        if len(phases) != 2 or any(len(cells) != 11 for cells in phases):
            raise ValueError('Both phases need eleven player assignments.')
        for cells in phases:
            if cells[0]['position'] != 'GK' or len({c['position'] for c in cells}) != 11:
                raise ValueError('Each phase needs one goalkeeper first and eleven distinct positions.')
            for c in cells:
                label(c['role'])
                family(c['position'])
                if not isinstance(c.get('instructions'), dict):
                    raise ValueError('Individual instructions are missing.')
        if not isinstance(team.get('instructions'), dict) or not isinstance(team.get('setpieces'), dict):
            raise ValueError('Team instructions and set-piece settings must be present.')
    data['schema'] = 3
    return data


def family(position):
    if position in fm26.POSITIONS:
        return position
    for prefix, result in [('DC', 'DC'), ('DM', 'DM'), ('MC', 'MC'), ('AMC', 'AMC'), ('ST', 'ST')]:
        if position.startswith(prefix) and position[len(prefix):] in ('L', 'R', 'C'):
            return result
    raise ValueError(f'Unsupported native position: {position}')


def shape(team):
    rows = []
    for i, (ip, op) in enumerate(zip(*team['phases'])):
        def role(cell):
            name = cell['role']
            if 'Playmaker' in name or 'Playmaking' in name:
                return 'AP'
            return 'TF' if 'TargetForward' in name else name
        rows.append((f'S{i:02d}', role(ip), role(op), [family(ip['position'])], '',
                     0, 0, 0, 0, [family(op['position'])]))
    return rows


def model_lineup(team, model):
    players = []
    for i, p in enumerate(team['players'][:team['roster_size']]):
        raw = dict(zip(fm26.ATTRIBUTES, p['attributes'][15:]))
        for key, name in PERSON.items():
            if key in p.get('native_profile', {}):
                raw[name] = p['native_profile'][key] * 5
        players.append(SimpleNamespace(uid=p.get('source_uid', i), dob=None, name=p['name'],
            full_name=p['name'], address=i, ca=p.get('native_profile', {}).get('current_ability', 0),
            raw=raw, positions=dict(zip(fm26.POSITIONS, p['attributes'][:15]))))
    slots = shape(team)
    chosen = selection.assign(players, slots, model)
    if len(chosen) != 11:
        missing = ', '.join(s[0] + ' ' + s[3][0] for s in slots if s[0] not in chosen)
        raise ValueError(f'{model} cannot fill {missing}. Check the roster and familiarity; no player was invented.')
    return [chosen[s[0]].address for s in slots]


def transplant(source, base, count):
    """Preserve active players; only carrier IDs/padding depend on the venue."""
    result = deepcopy(source)
    if count > len(base['players']) or any(i >= count for i in source['lineup']):
        raise ValueError('A starter lies outside the selected equal roster size. Reorder the imported roster first.')
    result['players'] = deepcopy(base['players'])
    for i, p in enumerate(source['players'][:count]):
        result['players'][i] = deepcopy(p)
        result['players'][i]['native_id'] = base['players'][i]['native_id']
    result['roster_size'] = count
    result.pop('squad', None)
    result.pop('roster_source', None)
    # Fixed neutral opposition avoids stale player-index targets when changing venue/lineup.
    result['opposition'] = deepcopy(base['opposition'])
    neutral = {'press': 0, 'mark': 0, 'tackle': 0, 'foot': 0, 'personal': False}
    result['opposition']['players'] = [deepcopy(neutral) for _ in base['opposition']['players']]
    result['opposition']['positions'] = {p: deepcopy(neutral) for p in base['opposition']['positions']}
    for cells in result['phases']:
        for c in cells:
            if c['instructions'].get('14') in (34, 35):
                c['instructions']['14'] = 0
            c['target_player'], c['target_position'] = 255, 0
    for p in result['players']:
        p.setdefault('native_profile', {}).update(CONTROLLED_START)
    result['captains'] = [i for i in result.get('captains', []) if i < count]
    result['takers'] = {k: [i for i in values if i < count] for k, values in result['takers'].items()}
    if 'role_priorities' in result['setpieces']:
        result['setpieces']['role_priorities'] = {k: [i for i in values if i < count]
            for k, values in result['setpieces']['role_priorities'].items()}
    return result


def player_from_live(player, template, today):
    """Replace known inputs, explicitly disclose fields the live reader lacks."""
    result = deepcopy(template)
    values = [player.positions.get(a, 0) for a in fm26.POSITIONS] + [player.raw.get(a) for a in fm26.ATTRIBUTES]
    for i, v in enumerate(values):
        integer(v, 0 if i < 15 else 1, 20 if i < 15 else 100, ATTRIBUTES[i])
    result.update(name=player.name, source_uid=player.uid, attributes=values)
    profile = result.setdefault('native_profile', {})
    for key, name in PERSON.items():
        value = player.raw.get(name)
        if value is None or value % 5:
            raise ValueError(f'{player.name}: {name} is unavailable.')
        profile[key] = integer(value // 5, 1, 20, name)
    profile['current_ability'] = integer(player.ca, 0, 200, 'CA')
    if getattr(player, 'dob', None):
        age = today.year - player.dob.year - ((today.month, today.day) < (player.dob.month, player.dob.day))
        profile['age'] = integer(age, 14, 60, 'Age')
    if getattr(player, 'height_cm', None):
        profile['height_cm'] = integer(player.height_cm, 140, 220, 'Height')
    if template.get('source_uid') != player.uid:
        raise ValueError('A live player needs his own imported native profile; cannot inherit another player’s traits.')
    for suffix in ('home', 'current', 'world'):
        value = getattr(player, 'reputation_' + suffix, None)
        if value is not None:
            profile[suffix + '_reputation'] = integer(value, 0, 10000, 'Reputation')
    return result


def build_plan(fixtures, options, defaults, replacements=None):
    """Build the complete frozen schedule before submitting any native jobs."""
    if not 1 <= len(fixtures) <= 12:
        raise ValueError('Select 1–12 verified fixture scenarios.')
    if any(not f.get('verified') for f in fixtures):
        raise ValueError('Review and verify every imported fixture before planning.')
    kind = options.get('kind', 'selection')
    if kind not in ('selection', 'attributes', 'familiarity', 'replacement'):
        raise ValueError('Unknown experiment type.')
    count = integer(options.get('roster_size', 23), 11, 23, 'Equal roster size')
    start = integer(options.get('first_seed', 1000), 0, 2**32-1, 'First seed')
    n = integer(options.get('exploration', 50), 2, 1000, 'Exploration seeds')
    m = integer(options.get('validation', 50), 2, 1000, 'Validation seeds')
    if start + n + m > 2**32:
        raise ValueError('Seed ranges exceed uint32.')
    stages = {'exploration': list(range(start, start+n)), 'validation': list(range(start+n, start+n+m))}
    venues = options.get('venues', ['home', 'away'])
    if not isinstance(venues, list) or not venues or len(set(venues)) != len(venues) or set(venues) - {'home', 'away'}:
        raise ValueError('Choose home, away, or both venues.')
    minimum = options.get('minimum_effect', .02)
    if type(minimum) not in (int, float) or not math.isfinite(minimum) or not 0 <= minimum <= 5:
        raise ValueError('Minimum useful xG difference must be 0–5.')
    documents = [scenario3(f['scenario']) for f in fixtures]
    first = documents[0]['teams'][0]
    if any(digest(d['teams'][0]) != digest(first) for d in documents[1:]):
        raise ValueError('The tested team must be identical across fixtures. Use “Use as opponent” to combine opponents with one baseline.')
    if any(count > t.get('roster_size', len(t['players'])) for d in documents for t in d['teams']):
        raise ValueError('A fixture has fewer players than the requested equal roster size.')
    base_team = transplant(first, defaults['teams'][0], count)
    variants = [{'id': 'baseline', 'name': 'Current XI', 'team': deepcopy(base_team), 'change': {}}]
    if kind == 'selection':
        variants = []
        profiles = {'grf': selection.ratings.RECORDS, 'role': selection.PROFILES,
                    'matchlab': selection.matchlab.PROFILE}
        for model in selection.MODELS:
            t = deepcopy(base_team)
            t['lineup'] = model_lineup(t, model)
            variants.append({'id': 'baseline' if model == 'grf' else model, 'name': model.upper(),
                'team': t, 'change': {'model': model, 'selection_version': selection.MODEL_VERSION,
                    'coefficient_hash': digest(profiles[model]),
                    'lineup': [{'slot': slot+1, 'roster_index': i, 'name': t['players'][i]['name'],
                                'source_uid': t['players'][i].get('source_uid')} for slot, i in enumerate(t['lineup'])]}})
    elif kind in ('attributes', 'familiarity'):
        slots = options.get('slots', [0])
        if not isinstance(slots, list) or not 1 <= len(slots) <= 11 or len(set(slots)) != len(slots):
            raise ValueError('Choose distinct starter slots.')
        for slot in slots:
            integer(slot, 0, 10, 'Starter slot')
        names = options.get('attributes', ['Pace']) if kind == 'attributes' else [options.get('position', 'DC')]
        if not isinstance(names, list) or not 1 <= len(names) <= 12 or len(set(names)) != len(names):
            raise ValueError('Choose 1–12 distinct attributes.')
        if any(name not in (VISIBLE if kind == 'attributes' else fm26.POSITIONS) for name in names):
            raise ValueError('Choose visible attributes or a valid familiarity position.')
        levels = options.get('levels', [9, 12, 15, 18] if kind == 'attributes' else [1, 10, 15, 20])
        if not isinstance(levels, list) or not 1 <= len(levels) <= 8 or len(set(levels)) != len(levels):
            raise ValueError('Choose 1–8 distinct target levels.')
        for level in levels:
            integer(level, 1, 20, 'Target level')
        for slot in slots:
            for name in names:
                index = ATTRIBUTES.index(name)
                before = base_team['players'][base_team['lineup'][slot]]['attributes'][index]
                for level in levels:
                    after = level * (5 if kind == 'attributes' else 1)
                    if after == before:
                        continue
                    team = deepcopy(base_team)
                    team['players'][team['lineup'][slot]]['attributes'][index] = after
                    variants.append({'id': f's{slot}a{index}v{after}', 'name': f'Slot {slot+1}: {name} = {level}',
                        'team': team, 'change': {'slot': slot, 'attribute': name, 'before': before,
                                               'after': after, 'display_delta': (after-before)/(5 if kind == 'attributes' else 1)}})
    else:
        slot = integer(options.get('slot', 0), 0, 10, 'Replacement starter slot')
        if not replacements or len(replacements) > 12:
            raise ValueError('Choose 1–12 replacement players from an imported squad or the live shortlist.')
        identities = [c['player'].get('source_uid') for c in replacements]
        known = [uid for uid in identities if uid is not None]
        if len(known) != len(set(known)):
            raise ValueError('Choose each replacement player only once.')
        roster_index = base_team['lineup'][slot]
        for i, candidate in enumerate(replacements):
            if any(p.get('source_uid') is not None and p.get('source_uid') == candidate['player'].get('source_uid')
                   for p in base_team['players'][:count]):
                raise ValueError('A replacement is already in the match roster. Use a lineup comparison instead.')
            team = deepcopy(base_team)
            team['players'][roster_index] = deepcopy(candidate['player'])
            team['players'][roster_index]['native_id'] = base_team['players'][roster_index]['native_id']
            team['players'][roster_index].setdefault('native_profile', {}).update(CONTROLLED_START)
            variants.append({'id': f'replacement{i}', 'name': candidate['player']['name'], 'team': team,
                'change': {'slot': slot, 'replacement': candidate['player'].get('source_uid'),
                           'cost': candidate.get('cost'), 'warnings': candidate.get('warnings', [])}})
    if not 2 <= len(variants) <= 49:
        raise ValueError('Plan 1–48 actual changes at once; narrow the slots, attributes or levels.')
    tasks, contexts = [], []
    for f, document in zip(fixtures, documents):
        for venue in venues:
            context = f['id'] + ':' + venue
            side = 0 if venue == 'home' else 1
            contexts.append({'id': context, 'opponent': document['teams'][1]['name'], 'venue': venue})
            for variant in variants:
                s = deepcopy(document)
                s['teams'][side] = transplant(variant['team'], defaults['teams'][side], count)
                s['teams'][1-side] = transplant(document['teams'][1], defaults['teams'][1-side], count)
                scenario3(s)
                for stage, seeds in stages.items():
                    task = {'context': context, 'side': side, 'variant': variant['id'], 'stage': stage,
                            'scenario': s, 'scenario_hash': digest(s), 'seeds': seeds}
                    task['id'] = digest({k: v for k, v in task.items() if k != 'scenario'})[:24]
                    tasks.append(task)
    total = sum(len(t['seeds']) for t in tasks)
    if total > MAX_MATCHES or len(tasks) > 1200:
        raise ValueError('Experiment exceeds 100,000 matches or 1,200 batches. Narrow the design.')
    # Exploration and validation are both pre-registered, avoiding post-selection tuning.
    tasks.sort(key=lambda t: (t['stage'] == 'validation', t['context'], t['variant'] != 'baseline', t['variant']))
    plan = {'schema': SCHEMA, 'name': label(options.get('name', 'Tactical experiment')),
        'kind': kind, 'scope': label(options.get('scope', 'Default career'), 250),
        'sources': [{k: f.get(k) for k in ('id', 'name', 'hash', 'source', 'verified_at')} for f in fixtures],
        'stages': stages, 'contexts': contexts,
        'variants': [{k: v for k, v in x.items() if k != 'team'} for x in variants],
        'tasks': tasks, 'total_matches': total, 'minimum_effect': minimum,
        'policy': {'initial_state': CONTROLLED_START, 'equal_roster_size': count,
                   'opposition_instructions': 'neutralized for all variants and venues',
                   'hidden_attributes_and_feet': 'preserved', 'validation': 'all variants; disjoint pre-registered seeds',
                   'uncertainty': 'paired seed-cluster bootstrap; family-wise Bonferroni intervals',
                   'scope': 'controlled detailed-engine experiment, not full career-match equivalence'}}
    plan['hash'] = digest(plan)
    return plan
