"""First-team coaching plans for the Rangers career. All game inputs are read-only."""
import json
from pathlib import Path

import staff
from staff_roles import BANDS, CATEGORIES, MENTAL, coach_points, stars

CAPTURE = json.loads(Path(__file__).with_name('rangers_coaching.json').read_text(encoding='utf-8'))
SPECIALISTS = {'Goalkeeping coach': 'gk', 'Fitness coach': 'fit', 'Set piece coach': 'sp'}
GENERAL = {'Manager', 'Assistant manager', 'Coach', 'First-team coach', 'Head of youth development'}


def directory_search(key, lead=None):
    """Use the strongest specialty and comparable attributes from this plan."""
    specialty = CATEGORIES[key][1]
    primary = max(specialty, key=specialty.get)
    supported = set(staff.ATTRS.values())
    if primary not in supported:
        return None
    fields = [name for name in specialty | MENTAL if name in supported]
    minimums = {primary: 1}  # Require a recorded specialty even when the position is vacant.
    for name in fields:
        value = (lead or {}).get('attributes', {}).get(name)
        if type(value) is int and 1 <= value <= 20:
            minimums[name] = value
        elif isinstance(value, str) and value in BANDS:
            minimums[name] = BANDS[value][0]
    return {'primary': primary, 'fields': fields, 'minimums': minimums,
            'reference': lead['name'] if lead else None}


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
    points = coach_points(coach['attributes'], key, human=coach.get('human', False))
    if points is None:
        return None
    return {'low': stars(points[0]), 'high': stars(points[1]), 'observed': False}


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


def archived_roster():
    """Use the most recent complete dated source for offline planning."""
    try:
        data = staff.snapshot()
        date = data['source']['date']
        rows = [r for r in data['rows'] if r['club'] == CAPTURE['club']]
        if (data['source'].get('game') == 'FM27' and date and date > CAPTURE['date']
                and any(r['name'] == CAPTURE['manager'] and r['job'] == 'Manager' for r in rows)):
            return {'date': date, 'rows': rows}, 'Staff export'
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return CAPTURE, 'Recorded assignments'


def report(params, roster=None):
    if roster is None:
        roster, source = archived_roster()
    else:
        source = 'Live FM contracts'
    historical = roster is CAPTURE
    rows = roster['coaches'] if historical else roster['rows']
    pool = []
    for row in sorted(rows, key=lambda r: (r.get('squad') != 'First team', r['name'].casefold())):
        if row['job'] not in GENERAL and row['job'] not in SPECIALISTS:
            continue
        uid = row['id']
        squad = row.get('squad', 'Confirm eligibility')
        default_in = historical or squad == 'First team'
        coach = {'id': uid, 'name': row['name'], 'job': row['job'], 'squad': squad,
                 'assigned': row.get('assigned', {}) if historical else {},
                 'attributes': row['attributes'], 'human': row.get('human') or row['name'] == CAPTURE['manager'],
                 'newer_attributes': not historical,
                 'included': (default_in or uid in params.get('include', [])) and uid not in params.get('exclude', [])}
        coach['ratings'] = {k: estimate(coach, k) for k in CATEGORIES}
        pool.append(coach)
    recorded = CAPTURE['coaches']
    baseline = {k: max((c['assigned'].get(k, 0) for c in recorded), default=0) for k in CATEGORIES}
    leads = choose_leads([c for c in pool if c['included']], baseline if historical else dict.fromkeys(CATEGORIES, 0))
    by_id = {c['id']: c for c in pool}
    return {'date': CAPTURE['date'], 'source': source, 'source_date': roster['date'],
            'live': source == 'Live FM contracts', 'recorded_coaches': recorded, 'coaches': pool,
            'categories': [{'key': k, 'name': name, 'weights': weights | MENTAL, 'current': baseline[k],
                            'workload': CAPTURE['workload'][k], 'lead': leads.get(k),
                            'staff_search': directory_search(k, by_id.get(leads.get(k)))}
                           for k, (name, weights) in CATEGORIES.items()]}
