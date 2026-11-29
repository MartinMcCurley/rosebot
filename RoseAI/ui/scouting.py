"""Read-only population search and an explicitly local similarity model.

No market/age eligibility gate: the browser includes every retained player.
Unknown data fails an active constraint, and is never replaced with zero.
"""
import datetime as dt
import json
import math

import engine
import selection
import recruitment
import world

fm26 = engine.fm26
ATTRIBUTES = tuple(fm26.ATTRIBUTES + fm26.PERSON_ATTRIBUTES)
SORTS = {'name', 'club', 'age', 'ca', 'pa', 'headroom', 'meta', 'potential_meta', 'value', 'asking_price', 'wage', 'pos', 'world',
         'expiry', 'similarity', 'scout_rating', 'recruitment_score', 'commitment'} | set(ATTRIBUTES)
SIMILARITY_NOTE = (
    'Rosebot similarity estimate, not Genie Scout\'s algorithm: 100 means matching '
    'the measured profile. 70% Match Lab-weighted attribute distance, 15% weaker foot '
    'and 15% selected-position familiarity. Attribute shortfalls have twice the '
    'squared penalty of surpluses. Uses current raw attributes only; no forecast '
    'or willingness to join is inferred.'
)


def number(value, label, low=0, high=1e12):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{label} must be a number.') from None
    if not math.isfinite(n) or not low <= n <= high:
        raise ValueError(f'{label} must be between {low:g} and {high:g}.')
    return n


def bounds(q, lower, upper, high):
    lo = number(q[lower], lower, high=high) if q.get(lower, '') != '' else None
    hi = number(q[upper], upper, high=high) if q.get(upper, '') != '' else None
    if lo is not None and hi is not None and lo > hi:
        raise ValueError(f'{lower} cannot exceed {upper}.')
    return lo, hi


def in_range(value, limits):
    lo, hi = limits
    return (lo is None and hi is None) or (value is not None and
           (lo is None or value >= lo) and (hi is None or value <= hi))


def attribute_value(player, name):
    raw = player.raw.get(name)
    return player.attributes.get(name) if raw is not None and 1 <= raw <= 100 else None


def similarity(reference, candidate, position):
    """A bounded profile-distance score; missing inputs remain unranked."""
    terms = {a: abs(w) for a, w in engine.matchlab.WEIGHTS[position].items()
             if w and a not in fm26.HIDDEN | fm26.FEET}
    needed = set(terms) | fm26.FEET
    if not terms or any(not 1 <= p.raw.get(a, 0) <= 100
                        for p in (reference, candidate) for a in needed):
        return None
    if any(not 1 <= p.positions.get(position, 0) <= 20 for p in (reference, candidate)):
        return None
    differences = {a: (candidate.raw[a] - reference.raw[a]) / 99 for a in terms}
    distance = math.sqrt(sum(terms[a] * d*d * (2 if d < 0 else 1)
                             for a, d in differences.items()) / sum(terms.values()))
    foot = abs(min(candidate.raw[a] for a in fm26.FEET) -
               min(reference.raw[a] for a in fm26.FEET)) / 99
    position_gap = abs(candidate.positions[position] - reference.positions[position]) / 19
    score = max(0, 100 * (1 - .7 * distance - .15 * foot - .15 * position_gap))
    weaknesses = sorted((a for a in terms if differences[a] < 0),
                        key=lambda a: terms[a] * differences[a]**2, reverse=True)[:3]
    return {'score': round(score, 2), 'shortfalls': [
        {'attribute': a, 'difference': round((candidate.raw[a] - reference.raw[a]) / 5, 1)}
        for a in weaknesses]}


class SearchIndex:
    """Reuse position scores only within one immutable reader snapshot."""
    def __init__(self):
        self.players = None
        self.stamp = None
        self.scores = {}

    def search(self, rose, query, name_override=lambda uid: None, *, shortlist=False, club_members=None, pool=None):
        if self.players is not rose.players or self.stamp != rose.loaded_at:
            self.players, self.stamp = rose.players, rose.loaded_at
            self.scores = {}
        ranks = world.for_rose(rose)
        return search(rose.players, rose.today(), query, name_override, self.scores, ranks,
                      shortlist=shortlist, club_members=club_members, pool=pool)


def search(players, today, q, name_override=lambda uid: None, scores=None, ranks=None, *, shortlist=False, club_members=None, pool=None):
    """q contains scalar query-string values. Filter first, paginate last."""
    config = recruitment.settings(q)
    if ranks is None:
        ranks = world.Rankings(players, today)
    ranges = {field: bounds(q, lower, upper, maximum) for field, lower, upper, maximum in (
        ('age', 'minage', 'maxage', 120), ('ca', 'minca', 'maxca', 200),
        ('pa', 'minpa', 'maxpa', 200), ('headroom', 'mingap', 'maxgap', 200),
        ('value', 'minvalue', 'maxvalue', 1e12), ('wage', 'minwage', 'maxwage', 1e9),
        ('meta', 'minmeta', 'maxmeta', math.inf),
        ('potential_meta', 'minpotentialmeta', 'maxpotentialmeta', math.inf),
        ('scout_rating', 'minrating', 'maxrating', 100),
        ('recruitment_score', 'minrecruitment', 'maxrecruitment', 100),
        ('commitment', 'mincommitment', 'maxcommitment', 1e12))}
    if not config['weights'] and (q.get('minrating') or q.get('maxrating') or q.get('sort') == 'scout_rating'):
        raise ValueError('Choose a role or custom model before filtering or sorting its rating.')
    try:
        attrs = json.loads(q.get('attributes', '{}'))
    except (TypeError, ValueError):
        raise ValueError('Attribute filters must be a JSON object.') from None
    if not isinstance(attrs, dict) or any(a not in ATTRIBUTES for a in attrs):
        raise ValueError('Unknown attribute filter.')
    attr_ranges = {}
    for a, limits in attrs.items():
        if not isinstance(limits, dict) or set(limits) - {'min', 'max'}:
            raise ValueError(f'{a} needs min and/or max bounds.')
        attr_ranges[a] = bounds(limits, 'min', 'max', 20)
        if any(x is not None and x < 1 for x in attr_ranges[a]):
            raise ValueError('Attribute bounds must be from 1 to 20.')
    columns = [a for a in q.get('columns', '').split(',') if a]
    if len(columns) > 12 or any(a not in ATTRIBUTES for a in columns):
        raise ValueError('Choose up to 12 known attribute columns.')
    pos = q.get('pos', '')
    if pos and pos not in engine.matchlab.POSITIONS:
        raise ValueError('Unknown position.')
    sort = q.get('sort', 'meta')
    if sort not in SORTS:
        raise ValueError('Unknown sort column.')
    direction = q.get('direction', 'desc')
    if direction not in ('asc', 'desc'):
        raise ValueError('Sort direction must be asc or desc.')
    limit = number(q.get('limit', 100), 'limit', 1, 200)
    offset = number(q.get('offset', 0), 'offset', 0, 10000000)
    if int(limit) != limit or int(offset) != offset:
        raise ValueError('Paging requires whole numbers.')
    limit, offset = int(limit), int(offset)
    contract = q.get('contract', '')
    if contract not in ('', 'free', 'contracted', 'expiring'):
        raise ValueError('Unknown contract filter.')
    expiry = q.get('expiry_before', '')
    expiry_date = dt.date.fromisoformat(expiry) if expiry else None
    reference = None
    if q.get('similar'):
        matches = [p for p in players if selection.player_key(p) == q['similar']]
        if len(matches) > 1:
            raise ValueError('Similarity reference has an ambiguous identity in this save; it cannot be safely resolved.')
        reference = matches[0] if matches else None
        if reference is None:
            raise ValueError('Similarity reference is not in this loaded save. Open a player again.')
        pos = pos or ranks.best(reference.raw, reference.positions)[0]
        if not pos or similarity(reference, reference, pos) is None:
            raise ValueError('Reference has incomplete data for similarity at this position.')
    elif sort == 'similarity':
        raise ValueError('Choose a reference player before sorting by similarity.')
    term, club = q.get('uid', '').strip().casefold(), q.get('club', '').strip().casefold()
    # The memory reader exposes the abbreviated "Ranger" label in this save.
    if club in ('rangers', 'rangers fc'):
        club = 'ranger'

    def add_potential(row, player):
        position = row['meta_pos']
        cache_key = (engine.matchlab.PROFILE['id'], player.address, position, 'potential')
        if row['meta'] is None:
            value = None
        elif scores is not None and cache_key in scores:
            value = scores[cache_key]
        else:
            value = ranks.position_score(
                engine.matchlab.potential_score(player.raw, position, player.ca, player.pa), position)
            if scores is not None:
                scores[cache_key] = value
        row['potential_meta'] = value

    # Ranking and filtering need the whole population. For ordinary browsing
    # project only the visible page, which can be small relative to the pool.
    potential_range = ranges['potential_meta']
    rank_potential = sort == 'potential_meta' or potential_range != (None, None)
    results = []
    for p in players:
        if pool is not None and p.address not in pool:
            continue
        if reference is not None and p.address == reference.address:
            continue
        name = name_override(p.uid) or p.name or f'uid {p.uid}'
        if term and not (str(p.uid).startswith(term) or term in name.casefold() or
                         term in (p.full_name or '').casefold()):
            continue
        if club_members is not None and p.address not in club_members:
            continue
        if club_members is None and club and club not in (p.club_label or '').casefold():
            continue
        if pos and p.positions.get(pos, 0) < selection.minimum(pos, 15):
            continue
        if config['positions'] and not any(p.positions.get(position, 0) >= selection.minimum(position, 15) for position in config['positions']):
            continue
        age = (today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))) if p.dob else None
        ca, pa = (p.ca if 1 <= p.ca <= 200 else None), (p.pa if 1 <= p.pa <= 200 else None)
        row = {'addr': hex(p.address), 'address': p.address, 'uid': p.uid, 'key': selection.player_key(p),
               'name': name, 'club': p.club_label, 'age': age, 'ca': ca, 'pa': pa,
               'headroom': max(0, pa-ca) if ca is not None and pa is not None else None,
               'value': 0 if p.unattached else (p.value or None), 'wage': p.wage,
               'asking_price': p.asking_price,
               'expiry': str(p.contract_expiry) if p.contract_expiry else None,
               'positions': p.positions, 'pos': '/'.join(p.natural_positions) or '-'}
        if any(not in_range(row[field], limits) for field, limits in ranges.items() if field in row):
            continue
        if contract == 'free' and not p.unattached or contract == 'contracted' and not p.contract_addr:
            continue
        if contract == 'expiring' and not (p.contract_expiry and 0 <= (p.contract_expiry - today).days <= 365):
            continue
        if expiry_date and not (p.contract_expiry and p.contract_expiry <= expiry_date):
            continue
        if any(not in_range(attribute_value(p, a), limits) for a, limits in attr_ranges.items()):
            continue
        score_key = (engine.matchlab.PROFILE["id"], p.address, pos)
        if scores is not None and score_key in scores:
            mp, score, raw_quality = scores[score_key]
        else:
            if pos:
                raw_quality = engine.meta_score(p, pos)
                mp, score = pos, ranks.position_score(raw_quality, pos)
            else:
                mp, score = ranks.best(p.raw, p.positions)
                raw_quality = engine.best_position(p)[1]
            if scores is not None:
                scores[score_key] = (mp, score, raw_quality)
        row.update(meta_pos=mp, meta=score, raw_quality=raw_quality)
        if sort == 'world':
            rank = ranks.summary(p, world.position_slot(mp), tactical=False) if mp else None
            row['world'] = rank['rank'] if rank else None
        if not in_range(row['meta'], ranges['meta']):
            continue
        if rank_potential:
            add_potential(row, p)
            if not in_range(row['potential_meta'], potential_range):
                continue
        row.update(recruitment.evaluate(p, row, config, explain=False))
        if any(not in_range(row[field], ranges[field]) for field in ('scout_rating', 'recruitment_score', 'commitment')):
            continue
        if reference is not None:
            report = similarity(reference, p, pos)
            if report is None:
                continue
            row.update(similarity=report['score'], shortfalls=report['shortfalls'])
        if sort in ATTRIBUTES:
            row[sort] = attribute_value(p, sort)
        row['_player'] = p
        results.append(row)
    def sort_value(row):
        value = row.get(sort)
        return value.casefold() if isinstance(value, str) else value
    # Stable record-address tie break; unknowns always last in both directions.
    results.sort(key=lambda r: r['address'])
    known = sorted((r for r in results if r.get(sort) is not None),
                   key=sort_value, reverse=direction == 'desc')
    results = known + [r for r in results if r.get(sort) is None]
    if shortlist:
        return [row['uid'] for row in results]
    total = len(results)
    offset = min(offset, ((total - 1) // limit) * limit) if total else 0
    page = results[offset:offset + limit]
    for row in page:
        player = row.pop('_player')
        if not rank_potential:
            add_potential(row, player)
        row['score_breakdown'] = recruitment.evaluate(player, row, config)['score_breakdown']
        row['attributes'] = {a: attribute_value(player, a) for a in columns}
    return {'total': total, 'loaded': len(players), 'offset': offset, 'limit': limit, 'rows': page,
            'recruitment': {'note': recruitment.NOTE, **{k:v for k,v in config.items() if k != 'positions'}},
            'reference': {'name': name_override(reference.uid) or reference.name or f'uid {reference.uid}',
                          'addr': hex(reference.address), 'position': pos} if reference else None,
            'similarity_note': SIMILARITY_NOTE if reference else None}
