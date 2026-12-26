"""Read-only population search and an explicitly local similarity model.

No market/age eligibility gate: the browser includes every retained player.
Unknown data fails an active constraint, and is never replaced with zero.
"""
import datetime as dt
import json
import math
import unicodedata

import development
import engine
import selection
import scout_conditions
import scout_sort
import recruitment
import search_csv
import world

fm26 = engine.fm26
ATTRIBUTES = tuple(fm26.ATTRIBUTES + fm26.PERSON_ATTRIBUTES)
ROLE_SORTS = {'role_meta', 'potential_role_meta'}
REPUTATIONS = ('reputation_current', 'reputation_home', 'reputation_world')
LOAN_LABELS = {'in':'Loaned in', 'out':'Loaned out'}
SORTS = ROLE_SORTS | {'name', 'club', 'age', 'ca', 'pa', 'headroom', 'meta', 'potential_meta', 'value', 'asking_price', 'wage', 'pos', 'world',
         'expiry', 'similarity', 'role_gain', 'role_slot', 'role_name', 'scout_rating', 'recruitment_score', 'commitment',
         'height_cm', 'stronger_foot', 'nationality_code', 'loan_status'} | set(REPUTATIONS) | set(ATTRIBUTES)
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


def observed(value, maximum):
    return value if 0 < (value or 0) <= maximum else None


def stronger_foot(raw):
    left, right = raw.get('LeftFoot'), raw.get('RightFoot')
    if not (left and right and 1 <= left <= 100 and 1 <= right <= 100):
        return None
    if left == right:
        return 'Equal'
    return 'Left' if left > right else 'Right'


def search_text(value):
    text = (value or '').casefold()
    if text.isascii():
        return text
    return ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))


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


def role_similarity(reference, candidate, role, slot=()):
    """Compare all scoring attributes using the current tactical role weights."""
    weights = selection.role_weights(role, slot)
    published = selection.published_role(slot, role)
    def level(player, attribute):
        value = player.raw[attribute]
        if published and attribute in selection.fm_role_weights.GROUPS[role][2]:
            return max(1, 100 - value)
        return value if published else max(5, value)
    gaps = {attribute: level(candidate, attribute) - level(reference, attribute)
            for attribute in weights}
    rms = math.sqrt(sum(weight * gaps[attr] ** 2 for attr, weight in weights.items())
                    / sum(weights.values()))
    shortfalls = sorted((attr for attr in weights if gaps[attr] < 0),
                        key=lambda attr: weights[attr] * gaps[attr] ** 2, reverse=True)
    return {'score': round(100 * (1 - rms / (99 if published else 95)), 2), 'shortfalls': [
        {'attribute': attr, 'difference': round(gaps[attr] / 5, 1)} for attr in shortfalls[:3]]}


class SearchIndex:
    """Reuse position scores only within one immutable reader snapshot."""
    def __init__(self):
        self.players = None
        self.stamp = None
        self.scores = {}

    def search(self, rose, query, name_override=lambda uid: None, *, shortlist=False, club_members=None, pool=None, shape=(), csv_columns=None, loans=None):
        if self.players is not rose.players or self.stamp != rose.loaded_at:
            self.players, self.stamp = rose.players, rose.loaded_at
            self.scores = {}
        ranks = world.for_rose(rose)
        return search(rose.players, rose.today(), query, name_override, self.scores, ranks,
                      shortlist=shortlist, club_members=club_members, pool=pool, shape=shape, csv_columns=csv_columns, loans=loans)


def search(players, today, q, name_override=lambda uid: None, scores=None, ranks=None, *, shortlist=False, club_members=None, pool=None, shape=(), csv_columns=None, loans=None):
    """q contains scalar query-string values. Filter first, paginate last."""
    config = recruitment.settings(q)
    grouped_conditions = scout_conditions.parse(q.get('conditions'), ATTRIBUTES)
    sort_keys = scout_sort.keys(q, SORTS)
    sort_fields = {field for field, direction in sort_keys}
    sorted_attributes = sort_fields.intersection(ATTRIBUTES)
    if ranks is None:
        ranks = world.Rankings(players, today)
    ranges = {field: bounds(q, lower, upper, maximum) for field, lower, upper, maximum in (
        ('age', 'minage', 'maxage', 120), ('ca', 'minca', 'maxca', 200),
        ('pa', 'minpa', 'maxpa', 200), ('headroom', 'mingap', 'maxgap', 200),
        ('height_cm', 'minheight', 'maxheight', 65534),
        *((name, 'min'+name, 'max'+name, 10000) for name in REPUTATIONS),
        ('value', 'minvalue', 'maxvalue', 1e12), ('wage', 'minwage', 'maxwage', 1e9),
        ('meta', 'minmeta', 'maxmeta', math.inf),
        ('potential_meta', 'minpotentialmeta', 'maxpotentialmeta', math.inf),
        ('role_meta', 'minrolemeta', 'maxrolemeta', math.inf),
        ('potential_role_meta', 'minpotentialrolemeta', 'maxpotentialrolemeta', math.inf),
        ('scout_rating', 'minrating', 'maxrating', 100),
        ('recruitment_score', 'minrecruitment', 'maxrecruitment', 100),
        ('commitment', 'mincommitment', 'maxcommitment', 1e12))}
    if not config['weights'] and (q.get('minrating') or q.get('maxrating') or 'scout_rating' in sort_fields):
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
    slot_id = q.get('slot', '')
    slots = [s for s in shape if slot_id == 'best' or s[0] == slot_id]
    if slots and sort_keys == [('meta', 'desc')]:
        sort_keys.append(('role_meta', 'desc'))
    if slot_id and not slots:
        raise ValueError('Choose a slot available in the current tactic.')
    if not slots and (sort_fields.intersection(ROLE_SORTS) or any(ranges[field] != (None, None) for field in ROLE_SORTS)):
        raise ValueError('Choose a tactic slot or best eligible role to use Role Meta.')
    limit = number(q.get('limit', 100), 'limit', 1, 200)
    offset = number(q.get('offset', 0), 'offset', 0, 10000000)
    if int(limit) != limit or int(offset) != offset:
        raise ValueError('Paging requires whole numbers.')
    limit, offset = int(limit), int(offset)
    contract = q.get('contract', '')
    foot = q.get('stronger_foot', '')
    if foot not in ('', 'Right', 'Left', 'Equal'):
        raise ValueError('Choose Left, Right or Equal for stronger foot.')
    loan = q.get('loan_status', '')
    if loan and loan not in LOAN_LABELS.values():
        raise ValueError('Choose a managed-club loan direction.')
    if loan and loans is None:
        raise ValueError('This scan has no verified managed-club loan directions.')
    nation = q.get('nationality_code', '').strip().upper()
    if nation and not (len(nation) == 3 and nation.isascii() and nation.isalpha()):
        raise ValueError('Enter the three-letter FM primary nationality code.')
    if contract not in ('', 'free', 'contracted', 'expiring'):
        raise ValueError('Unknown contract filter.')
    expiry = q.get('expiry_before', '')
    expiry_date = dt.date.fromisoformat(expiry) if expiry else None
    reference = None
    replacement = q.get('replace')
    role = selection.role_profile(slots[0]) if slots and slot_id != 'best' else None
    reference_meta = None
    if replacement and (not role or q.get('similar')):
        raise ValueError('Choose one configured tactical role for a replacement search.')
    if 'role_gain' in sort_fields and not replacement:
        raise ValueError('Choose a role replacement reference before sorting by gain.')
    reference_key = replacement or q.get('similar')
    if reference_key:
        matches = [p for p in players if selection.player_key(p) == reference_key]
        if len(matches) > 1:
            raise ValueError('Similarity reference has an ambiguous identity in this save; it cannot be safely resolved.')
        reference = matches[0] if matches else None
        if reference is None:
            raise ValueError('Similarity reference is not in this loaded save. Open a player again.')
        if replacement:
            reference_meta = ranks.eligible_slot_score(reference, slots[0])
            if reference_meta is None:
                raise ValueError('Reference is ineligible or has incomplete attributes for this role.')
        else:
            pos = pos or ranks.best(reference.raw, reference.positions)[0]
            if not pos or similarity(reference, reference, pos) is None:
                raise ValueError('Reference has incomplete data for similarity at this position.')
    elif 'similarity' in sort_fields:
        raise ValueError('Choose a reference player before sorting by similarity.')
    term, club = search_text(q.get('uid', '').strip()), search_text(q.get('club', '').strip())
    # The memory reader exposes the abbreviated "Ranger" label in this save.
    if club in ('rangers', 'rangers fc'):
        club = 'ranger'

    def add_potential(row, player):
        position = row['meta_pos']
        cache_key = (engine.matchlab.PROFILE['id'], player.address, position, 'potential', row['age'])
        if row['meta'] is None:
            value = None
        elif scores is not None and cache_key in scores:
            value = scores[cache_key]
        else:
            value = ranks.position_score(
                engine.matchlab.potential_score(player.raw, position, player.ca, player.pa, row['age']), position)
            if scores is not None:
                scores[cache_key] = value
        row['potential_meta'] = value

    role_index = ranks.role_index(slots) if slots else {}
    role_keys = {s[0]: ranks.slot_key(s, 'matchlab') for s in slots}
    role_bases = {s[0]: 'role' if selection.role_profile(s) else 'position' for s in slots}

    def add_role_potential(row, player):
        match = role_index.get(row['addr'])
        if not match:
            row['potential_role_meta'] = None
            return
        slot = match[0]
        key = ('potential_role_meta', role_keys[slot[0]], player.address, row['age'])
        if scores is not None and key in scores:
            value = scores[key]
        else:
            value = ranks.potential_slot_score(player, slot, row['age'])
            if scores is not None:
                scores[key] = value
        row['potential_role_meta'] = value

    # Ranking and filtering need the whole population. For ordinary browsing
    # project only the visible page, which can be small relative to the pool.
    potential_range = ranges['potential_meta']
    rank_potential = 'potential_meta' in sort_fields or potential_range != (None, None)
    role_potential_range = ranges['potential_role_meta']
    rank_role_potential = 'potential_role_meta' in sort_fields or role_potential_range != (None, None)
    results = []
    for p in players:
        if pool is not None and p.address not in pool:
            continue
        if reference is not None and p.address == reference.address:
            continue
        name = name_override(p.uid) or p.name or f'uid {p.uid}'
        if term and not (str(p.uid).startswith(term) or term in search_text(name) or
                         term in search_text(p.full_name)):
            continue
        if club_members is not None and p.address not in club_members:
            continue
        if club_members is None and club and club not in search_text(p.club_label) and club not in search_text(p.club):
            continue
        if pos and p.positions.get(pos, 0) < selection.minimum(pos, 15):
            continue
        if config['positions'] and not any(p.positions.get(position, 0) >= selection.minimum(position, 15) for position in config['positions']):
            continue
        age = development.age_on(p.dob, today)
        ca, pa = (p.ca if 1 <= p.ca <= 200 else None), (p.pa if 1 <= p.pa <= 200 else None)
        addr = hex(p.address)
        slot, role_meta = role_index.get(addr, (None, None))
        if slot_id and slot_id != 'best' and slot is None:
            continue
        row = {'addr': addr, 'address': p.address, 'uid': p.uid, 'key': selection.player_key(p),
               'name': name, 'club': p.club_label, 'age': age, 'ca': ca, 'pa': pa,
               'height_cm': observed(p.height_cm, 65534),
               'stronger_foot': stronger_foot(p.raw), 'nationality_code': p.nationality_code,
               'loan_status': LOAN_LABELS.get(loans.get(p.address)) if loans is not None else None,
               'headroom': max(0, pa-ca) if ca is not None and pa is not None else None,
               'value': 0 if p.unattached else (p.value or None), 'wage': p.wage,
               'asking_price': p.asking_price,
               'expiry': str(p.contract_expiry) if p.contract_expiry else None,
               'positions': p.positions, 'pos': '/'.join(p.natural_positions) or None,
               'role_slot': slot[0] if slot else None, 'role_name': slot[1] if slot else None,
               'role_meta': role_meta, 'role_score_basis': role_bases[slot[0]] if slot else None}
        for field in REPUTATIONS:
            row[field] = observed(getattr(p, field), 10000)
        if ((foot and row['stronger_foot'] != foot) or (loan and row['loan_status'] != loan)
                or (nation and row['nationality_code'] != nation)):
            continue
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
        if grouped_conditions and not grouped_conditions.matches(p, row, attribute_value):
            continue
        rated_position = slot[3][0] if slot and slot_id != 'best' else pos
        score_key = (engine.matchlab.PROFILE["id"], p.address, rated_position)
        if scores is not None and score_key in scores:
            mp, score, raw_quality = scores[score_key]
        else:
            if rated_position:
                raw_quality = engine.meta_score(p, rated_position)
                mp, score = rated_position, ranks.position_score(raw_quality, rated_position)
            else:
                mp, score = ranks.best(p.raw, p.positions)
                raw_quality = engine.best_position(p)[1]
            if scores is not None:
                scores[score_key] = (mp, score, raw_quality)
        row.update(meta_pos=mp, meta=score, raw_quality=raw_quality)
        if role:
            row['raw_quality'] = selection.role_score(p.raw, role, published=selection.published_role(slots[0], role))
            row['quality_role'] = role
        if 'world' in sort_fields:
            rank = ranks.summary(p, world.position_slot(mp), tactical=False) if mp else None
            row['world'] = rank['rank'] if rank else None
        if not in_range(row['meta'], ranges['meta']):
            continue
        if rank_potential:
            add_potential(row, p)
            if not in_range(row['potential_meta'], potential_range):
                continue
        if rank_role_potential:
            add_role_potential(row, p)
            if not in_range(row['potential_role_meta'], role_potential_range):
                continue
        row.update(recruitment.evaluate(p, row, config, explain=False))
        if any(not in_range(row[field], ranges[field]) for field in ('scout_rating', 'recruitment_score', 'commitment')):
            continue
        if reference is not None:
            if replacement:
                row['role_gain'] = role_meta - reference_meta
                report = role_similarity(reference, p, role, slots[0])
            else:
                report = similarity(reference, p, pos)
            if report is None:
                continue
            row.update(similarity=report['score'], shortfalls=report['shortfalls'])
        for field in sorted_attributes:
            row[field] = attribute_value(p, field)
        row['_player'] = p
        results.append(row)
    results = scout_sort.order(results, sort_keys)
    if shortlist:
        return [row['uid'] for row in results]
    if csv_columns is not None:
        attributes = set(csv_columns).intersection(ATTRIBUTES)
        for row in results:
            player = row.pop('_player')
            if 'potential_meta' in csv_columns and not rank_potential:
                add_potential(row, player)
            if 'potential_role_meta' in csv_columns and not rank_role_potential:
                add_role_potential(row, player)
            if 'world' in csv_columns and 'world' not in sort_fields and row['meta_pos']:
                _, by_addr = ranks.board(world.position_slot(row['meta_pos']), tactical=False)
                row['world'] = by_addr.get(row['addr'], {}).get('rank')
            row.update((field, attribute_value(player, field)) for field in attributes)
        return search_csv.encode(csv_columns, results, config['years'], bool(replacement), fm26.HIDDEN)
    total = len(results)
    offset = min(offset, ((total - 1) // limit) * limit) if total else 0
    page = results[offset:offset + limit]
    for row in page:
        player = row.pop('_player')
        if not rank_potential:
            add_potential(row, player)
        if not rank_role_potential:
            add_role_potential(row, player)
        row['score_breakdown'] = recruitment.evaluate(player, row, config)['score_breakdown']
        row['attributes'] = {a: attribute_value(player, a) for a in columns}
    return {'total': total, 'loaded': len(players), 'offset': offset, 'limit': limit, 'rows': page,
            'recruitment': {'note': recruitment.NOTE, **{k:v for k,v in config.items() if k != 'positions'}},
            'reference': {'name': name_override(reference.uid) or reference.name or f'uid {reference.uid}',
                          'addr': hex(reference.address), 'position': slots[0][3][0] if replacement else pos,
                          'role': role if replacement else None, 'role_meta': reference_meta} if reference else None,
            'similarity_note': 'Distance across weighted role attributes.' if replacement else SIMILARITY_NOTE if reference else None}
