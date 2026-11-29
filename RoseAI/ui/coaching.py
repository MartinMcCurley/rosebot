"""First-team coaching plans for the Rangers career. All game inputs are read-only."""
import json
from pathlib import Path

import staff

CAPTURE = json.loads(Path(__file__).with_name('rangers_coaching.json').read_text(encoding='utf-8'))
# FM Calc's FM27 profile, https://fmcalc.com/ . Specialist weights differ for possession.
CATEGORIES = {
    'at': ('Attacking Tactical', {'Attacking': 6, 'Tactical': 3}),
    'ac': ('Attacking Technical', {'Attacking': 6, 'Technical': 3}),
    'dt': ('Defending Tactical', {'Defending': 6, 'Tactical': 3}),
    'dc': ('Defending Technical', {'Defending': 6, 'Technical': 3}),
    'pt': ('Possession Tactical', {'Possession': 3, 'Tactical': 6}),
    'pc': ('Possession Technical', {'Possession': 3, 'Technical': 6}),
    'gk': ('Goalkeeping', {'Goalkeeping': 9}),
    'fit': ('Fitness', {'Fitness': 9}),
    'sp': ('Set Pieces', {'Set pieces': 6, 'Tactical knowledge': 3}),
}
MENTAL = {'Authority': 2, 'Determination': 2, 'Motivating': 2}
BANDS = {'Unsuited': (1, 3), 'Reasonable': (4, 6), 'Competent': (7, 9),
         'Average': (10, 11), 'Good': (12, 14), 'Very Good': (15, 17),
         'Outstanding': (18, 19), 'Elite': (20, 20)}
SPECIALISTS = {'Goalkeeping coach': 'gk', 'Fitness coach': 'fit', 'Set piece coach': 'sp'}
GENERAL = {'Manager', 'Assistant manager', 'Coach', 'First-team coach', 'Head of youth development'}


def stars(points):
    return min(5, (points // 30 + 1) / 2)


def estimate(coach, key):
    specialist = SPECIALISTS.get(coach['job'])
    if specialist and key != specialist:
        return None
    assigned = coach['assigned']
    solo = len(assigned) == 1 and key in assigned
    required = CATEGORIES[key][1] | MENTAL
    if solo and (not coach['newer_attributes'] or
                 not all(coach['attributes'].get(name) is not None for name in required)):
        rating = assigned[key]
        return {'low': rating, 'high': rating, 'observed': True}
    low = high = 0
    for name, weight in required.items():
        value = coach['attributes'].get(name)
        if isinstance(value, (int, float)):
            bounds = (value, value)
        elif value in BANDS:
            bounds = BANDS[value]
        elif name not in ('Authority', 'Tactical knowledge') or not coach['attributes']:
            return None
        else:
            bounds = (1, 20)
        low += bounds[0] * weight
        high += bounds[1] * weight
    return {'low': stars(low), 'high': stars(high), 'observed': False}


def choose_leads(coaches, baseline):
    """Match distinct coaches to areas. Compare only plans covering the same cells.

    Prefer coverage, avoid lower-bound regressions, then maximise lower and upper
    stars. Favour existing assignments when otherwise tied.
    """
    keys = list(CATEGORIES)
    plans = {0: ((0, 0, 0, 0), {})}
    for coach in coaches:
        next_plans = plans.copy()
        for mask, (score, leads) in plans.items():
            for index, key in enumerate(keys):
                bit = 1 << index
                rating = coach['ratings'].get(key)
                if mask & bit or not rating:
                    continue
                low = rating['low']
                candidate = (score[0] + min(0, low - baseline[key]),
                             score[1] + low, score[2] + rating['high'],
                             score[3] + int(key in coach['assigned']))
                next_mask = mask | bit
                if next_mask not in next_plans or candidate > next_plans[next_mask][0]:
                    next_plans[next_mask] = (candidate, leads | {key: coach['id']})
        plans = next_plans
    best = max(plans, key=lambda mask: (mask.bit_count(), plans[mask][0]))
    return plans[best][1]


def report(params, live_date=None):
    captured = {c['id']: c for c in CAPTURE['coaches']}
    try:
        data = staff.snapshot()
        club_rows = {r['id']: r for r in data['rows'] if r['club'] == CAPTURE['club']}
        # Other saves may share the same club and real-world staff IDs.
        if data['source'].get('game') != 'FM27' or not any(
                r['name'] == CAPTURE['manager'] and r['job'] == 'Manager' for r in club_rows.values()):
            raise ValueError('Snapshot belongs to another career.')
        source_date = data['source']['date']
    except (OSError, ValueError, TypeError, KeyError):
        club_rows, source_date = {}, None
    extra = [r for uid, r in club_rows.items() if uid not in captured and
             r['job'] in GENERAL | SPECIALISTS.keys()]
    newer = bool(source_date and source_date > CAPTURE['date'])
    pool = []
    for person in [*captured.values(), *sorted(extra, key=lambda r: r['name'])]:
        uid = person['id']
        known = uid in captured
        row = club_rows.get(uid)
        attrs = {k: v for k, v in (row or {}).get('attributes', {}).items() if v is not None}
        profile = person['attributes'] if known else {}
        values = (profile | attrs) if newer else (attrs | profile)
        default_in = known and (not newer or row is not None)
        coach = {'id': uid, 'name': person['name'], 'job': person['job'],
                 'squad': person.get('squad', 'Confirm eligibility'), 'captured': known,
                 'assigned': person.get('assigned', {}), 'attributes': values,
                 'newer_attributes': newer and row is not None,
                 'included': (default_in or uid in params.get('include', [])) and uid not in params.get('exclude', [])}
        coach['ratings'] = {k: estimate(coach, k) for k in CATEGORIES}
        pool.append(coach)
    baseline = {k: max((c['assigned'].get(k, 0) for c in captured.values()), default=0) for k in CATEGORIES}
    leads = choose_leads([c for c in pool if c['included']], baseline)
    return {'date': CAPTURE['date'], 'live_date': str(live_date) if live_date else None,
            'source_date': source_date, 'coaches': pool,
            'categories': [{'key': k, 'name': name, 'weights': weights | MENTAL, 'current': baseline[k],
                            'workload': CAPTURE['workload'][k], 'lead': leads.get(k)}
                           for k, (name, weights) in CATEGORIES.items()]}
