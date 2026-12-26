"""Bounded CA leaderboards and the high-potential youth cohort at a save date."""
from collections import Counter
import heapq

import career
import development
import selection
import staff


TOP = 100
MIN_PA = 145


def _player_rankings(rose, tracked_keys=frozenset(), club_members=frozenset()):
    people = [(selection.player_key(p), p) for p in rose.players]
    counts = Counter(key for key, _ in people)
    unique = [(key, p) for key, p in people if counts[key] == 1]
    eligible = ((key, p) for key, p in unique if staff.bounded(p.ca, 1, 200))
    top = heapq.nsmallest(TOP, eligible, key=lambda item: (
        -item[1].ca, -(staff.bounded(item[1].pa, 1, 200) or 0), item[0]))
    ranks = {key: rank for rank, (key, _) in enumerate(top, 1)}
    rows = []
    for key, p in unique:
        age = development.age_on(p.dob, rose.game_date)
        pa = staff.bounded(p.pa, 1, 200)
        youth = age is not None and 15 <= age <= 20
        prospect = youth and pa is not None and pa >= MIN_PA
        club_youth = youth and getattr(p, 'address', None) in club_members
        followed = key in tracked_keys
        if not prospect and not club_youth and key not in ranks and not followed:
            continue
        rows.append({'key': key, 'uid': p.uid, 'name': p.name or f'uid {p.uid}',
                     'club': p.club_label or '', 'ca': staff.bounded(p.ca, 1, 200), 'pa': pa,
                     'rank': ranks.get(key), 'prospect': prospect, 'club_youth': club_youth,
                     'followed': followed, 'age': age,
                     'positions': {pos: staff.bounded(v, 0, 20) for pos, v in p.positions.items()},
                     'attributes': {attr: staff.bounded(v, 1, 20) for attr, v in p.attributes.items()},
                     'captured': rose.game_date.isoformat()})
    rows.sort(key=lambda row: (row['rank'] or TOP + 1, -(row['pa'] or 0), row['key']))
    return rows, {'status': 'available', 'source': 'Rosebot loaded men’s player population',
                  'date': rose.game_date.isoformat(), 'population': len(people), 'count': len(top),
                  'ambiguous': len(people) - len(unique), 'prospects': sum(r['prospect'] for r in rows),
                  'followed': sum(r['followed'] and not r['prospect'] for r in rows),
                  'club_youth': sum(r['club_youth'] for r in rows),
                  'message': 'Top 100 by current ability, ages 15–20 with PA 145+, own club youth and previously tracked players.'}


def _export_matches(source, date):
    clubs = {career.CLUB.casefold(), career.CLUB.casefold() + ' fc'}
    names = {career.NAME.casefold(), career.NAME.casefold() + ' mccurley'}
    return (source.get('game') == 'FM27' and source.get('date') == date and
            any(isinstance(m, dict) and str(m.get('club')).strip().casefold() in clubs
                and str(m.get('name')).strip().casefold() in names
                for m in source.get('managers') or []))


def _staff_rankings(rose, staff_pool, team):
    import fm_staff

    date = rose.game_date.isoformat()
    reasons = []
    try:
        data = fm_staff.world_leaders(rose, TOP)
        message = 'Highest current ability among the loaded FM staff and player/staff records.'
    except (ValueError, OSError, RuntimeError) as error:
        reasons.append(str(error))
        try:
            data = staff.snapshot()
            if not _export_matches(data['source'], date):
                stamp = data['source'].get('date') or 'unknown'
                raise ValueError(f'The staff export dated {stamp} does not match this date and career.')
            message = 'Highest current ability in the dated FMSuperScout staff directory.'
        except (ValueError, OSError, TypeError, KeyError) as error:
            reasons.append(str(error))
            try:
                if staff_pool and staff_pool.token and staff_pool.snapshot == rose.loaded_at:
                    data = staff_pool.resolve(staff_pool.token, rose.loaded_at)
                elif team:
                    pool = fm_staff.StaffPool()
                    pool.load(rose, team)
                    data = pool.data
                else:
                    raise ValueError('No current FM Staff Recruitment list.')
                if not data['source'].get('live') or data['source'].get('date') != date:
                    raise ValueError('The recruitment list has a different capture date.')
                message = 'Highest current ability in the manager’s filtered Staff Recruitment results.'
            except (ValueError, OSError, RuntimeError) as error:
                reasons.append(str(error))
                return [], {'status': 'unavailable', 'source': '', 'date': None,
                            'population': 0, 'count': 0, 'message': ' '.join(reasons)}
    people = data['rows']
    counts = Counter(str(p.get('id')) for p in people)
    eligible = (p for p in people if str(p.get('id')).isdecimal() and int(p['id']) > 0
                and counts[str(p['id'])] == 1 and staff.bounded(p.get('ca'), 1, 200))
    top = heapq.nsmallest(TOP, eligible, key=lambda p: (
        -p['ca'], -(staff.bounded(p.get('pa'), 1, 200) or 0), int(p['id'])))
    rows = [{**p, 'key': 'staff:' + str(p['id']), 'uid': int(p['id']), 'rank': rank}
            for rank, p in enumerate(top, 1)]
    return rows, {'status': 'available', 'source': data['source']['name'], 'date': date,
                  'population': data.get('population', len(people)), 'count': len(rows),
                  'ambiguous': data.get('ambiguous', sum(n for n in counts.values() if n > 1)),
                  'message': message}


def capture(rose, staff_pool=None, team=None, tracked_keys=frozenset()):
    """Called under the Rose lock after the server validates the current career."""
    if not rose.game_date or rose.date_source != 'live game clock' or not rose.players:
        raise ValueError('A dated live player population is required for the archive.')
    members = set()
    if team:
        import manager
        squad = [p for p in rose.players if p.team_addr == team]
        if squad or getattr(rose, 'rosters', None) is not None:
            members = {p.address for p in manager.club_roster(rose, team, squad)}
    players, player_coverage = _player_rankings(rose, tracked_keys, members)
    staff_rows, staff_coverage = _staff_rankings(rose, staff_pool, team)
    return {'players': players, 'staff': staff_rows, 'coverage': {
        'build': rose.build.name, 'players': player_coverage, 'staff': staff_coverage}}
