"""Explicit selection policy and exact assignment, independent of request state."""
import hashlib
import json
import career
import ratings
import matchlab
import fm_role_weights

MODEL_VERSION = 'ip-meta-2026-12-11-role-source-v6'
FOOT_PENALTY = 1
POLICY_PATH = career.DATA / 'selection-policy.json'


def validate_threshold(value):
    if type(value) is not int or not 1 <= value <= 20:
        raise ValueError('Minimum outfield familiarity must be a whole number from 1 to 20.')
    return value


def load_threshold():
    if not POLICY_PATH.exists():
        return 15
    return validate_threshold(json.loads(POLICY_PATH.read_text())['minimum'])


MINIMUM = load_threshold()


def set_threshold(value):
    global MINIMUM
    validate_threshold(value)
    POLICY_PATH.parent.mkdir(parents=True, exist_ok=True)
    pending = POLICY_PATH.with_suffix('.tmp')
    pending.write_text(json.dumps({'minimum': value}), encoding='utf8')
    pending.replace(POLICY_PATH)
    MINIMUM = value

MODELS = ('grf', 'role', 'matchlab')
# Rosebot judgement, not FM or Genie Scout coefficients. All weights are public.
PROFILES = {
    'Goalkeeper': {'Reflexes': 3, 'Handling': 3, 'OneOnOnes': 3, 'Positioning': 2, 'AerialReach': 2},
    'Centre-back': {'Tackling': 3, 'Marking': 3, 'Positioning': 3, 'Heading': 2, 'JumpingReach': 2, 'Pace': 2},
    'Wing-back': {'Tackling': 2, 'Positioning': 3, 'WorkRate': 3, 'Stamina': 3, 'Pace': 2, 'Crossing': 2},
    'Holding midfielder': {'Positioning': 3, 'Tackling': 3, 'Anticipation': 2, 'Decisions': 2, 'Passing': 2, 'Teamwork': 2},
    'Central midfielder': {'Passing': 3, 'Decisions': 3, 'WorkRate': 2, 'Stamina': 2, 'FirstTouch': 2, 'Tackling': 2},
    'Winger': {'Dribbling': 3, 'Crossing': 3, 'Acceleration': 3, 'Pace': 3, 'OffTheBall': 2, 'Technique': 2},
    'Playmaker': {'Passing': 3, 'Vision': 3, 'FirstTouch': 2, 'Technique': 2, 'Decisions': 3, 'Composure': 2},
    'Forward': {'Finishing': 3, 'OffTheBall': 3, 'Acceleration': 2, 'Composure': 3, 'FirstTouch': 2, 'Anticipation': 2},
    'Target forward': {'Heading': 3, 'JumpingReach': 3, 'Strength': 3, 'Finishing': 2, 'FirstTouch': 2},
}
POSITION_PROFILE = {'GK': 'Goalkeeper', 'DC': 'Centre-back', 'DL': 'Wing-back', 'DR': 'Wing-back',
                    'WBL': 'Wing-back', 'WBR': 'Wing-back', 'DM': 'Holding midfielder', 'MC': 'Central midfielder',
                    'ML': 'Winger', 'MR': 'Winger', 'AML': 'Winger', 'AMR': 'Winger', 'AMC': 'Playmaker', 'ST': 'Forward'}

# Attribute membership comes from the FM27 in-possession panels reported by the manager.
# These two lists preserve the club's original key and preferred FM attributes.
ROLE_ATTRIBUTES = {
    'W': ('Crossing', 'Dribbling', 'Technique', 'Teamwork', 'Acceleration', 'Pace', 'Agility'),
    'P': ('Composure', 'Concentration', 'Finishing', 'Heading', 'OffTheBall', 'Anticipation', 'Acceleration'),
    'DLF': ('Strength', 'Composure', 'Finishing', 'OffTheBall', 'FirstTouch', 'Technique'),
    'DM': ('Teamwork', 'Concentration', 'Tackling', 'Anticipation', 'Positioning'),
    'DLP': ('Teamwork', 'Composure', 'Passing', 'Vision', 'Decisions', 'FirstTouch', 'Technique'),
    'FR': ('Dribbling', 'LongShots', 'OffTheBall', 'Passing', 'Vision', 'FirstTouch', 'Technique', 'Flair'),
    'AWB': ('Crossing', 'Dribbling', 'OffTheBall', 'Technique', 'Teamwork', 'WorkRate', 'Acceleration', 'Stamina'),
    'BCB': ('Heading', 'Marking', 'Passing', 'Tackling', 'Anticipation', 'Positioning', 'Strength', 'JumpingReach'),
    'BGK': ('Handling', 'AerialReach', 'CommandOfArea', 'Communication', 'Kicking', 'Positioning', 'Reflexes', 'Agility'),
}
PREFERRED_WEIGHT = 0.5
ROLE_PREFERRED = {
    'W': ('OffTheBall', 'Passing', 'Anticipation', 'FirstTouch', 'Flair', 'WorkRate', 'Stamina', 'Balance'),
    'P': ('FirstTouch', 'Technique', 'Decisions', 'Balance'),
    # Composure was also highlighted as preferred. It already counts as a key above.
    'DLF': ('Dribbling', 'Passing', 'Anticipation', 'Decisions', 'Teamwork', 'Vision', 'Balance'),
    'FR': ('Crossing', 'Finishing', 'Anticipation', 'Decisions', 'Acceleration', 'Agility'),
    'AWB': ('FirstTouch', 'Marking', 'Passing', 'Tackling', 'Anticipation', 'Decisions', 'Flair', 'Positioning', 'Balance'),
    'DM': ('FirstTouch', 'Marking', 'Passing', 'Aggression', 'Composure', 'Decisions', 'WorkRate', 'Stamina', 'Strength'),
    'DLP': ('Marking', 'Tackling', 'Anticipation', 'Concentration', 'OffTheBall', 'Positioning', 'WorkRate', 'Balance', 'Stamina'),
    'BCB': ('FirstTouch', 'Technique', 'Aggression', 'Bravery', 'Concentration', 'Decisions', 'Vision', 'Pace'),
    'BGK': ('Eccentricity', 'OneOnOnes', 'Passing', 'Throwing', 'Anticipation', 'Composure', 'Decisions'),
}
# Full weight for replicated role results, half for DM positional evidence.
# These weights are club choices. See docs/matchlab_ratings.md for the trials.
ROLE_RESEARCH = {
    'BCB': {'Acceleration': 1, 'Stamina': 1},
    'AWB': {'Pace': 1},
    'FR': {'Acceleration': 1, 'JumpingReach': 1, 'Pace': 1},
    'P': {'JumpingReach': 1},
    'DM': {'Acceleration': .5, 'Pace': .5},
    'DLP': {'Acceleration': .5, 'Pace': .5},
}
ROLE_WEIGHTS = {role: dict.fromkeys(ROLE_PREFERRED[role], PREFERRED_WEIGHT) | dict.fromkeys(keys, 1)
                      | ROLE_RESEARCH.get(role, {})
                for role, keys in ROLE_ATTRIBUTES.items()}
ROLE_TOTALS = {role: sum(weights.values()) for role, weights in ROLE_WEIGHTS.items()}
IP_ROLES = {
    **{(position, label): 'W' for position in ('ML', 'MR', 'AML', 'AMR') for label in ('w', 'winger')},
    ('ST', 'p'): 'P', ('ST', 'poacher'): 'P',
    ('ST', 'dlf'): 'DLF', ('ST', 'deep lying forward'): 'DLF',
    ('DM', 'dm'): 'DM', ('DM', 'defensive midfielder'): 'DM',
    ('DM', 'dlp'): 'DLP', ('DM', 'deep lying playmaker'): 'DLP',
    ('AMC', 'fr'): 'FR', ('AMC', 'free role'): 'FR',
    ('WBL', 'awb'): 'AWB', ('WBL', 'advanced wing back'): 'AWB',
    ('WBR', 'awb'): 'AWB', ('WBR', 'advanced wing back'): 'AWB',
    ('DC', 'bcb'): 'BCB', ('DC', 'ball playing centre back'): 'BCB',
    ('DC', 'bpd'): 'BCB', ('DC', 'ball playing defender'): 'BCB',
    ('GK', 'bgk'): 'BGK', ('GK', 'ball playing goalkeeper'): 'BGK',
}


def player_key(p):
    """Addresses change on reload; UID alone is not unique in FM."""
    identity = f'{p.uid}|{p.dob}|{getattr(p, "full_name", None) or p.name}'
    return hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]


def phases(slot):
    return slot[3][0], slot[9][0] if len(slot) > 9 and slot[9] else slot[3][0]


def role_profile(slot):
    if len(slot) <= 13 or not slot[13]:
        return None
    label = slot[1].strip().lower().replace('-', ' ')
    if uses_fm_weights(slot) and slot[3][0] == 'GK' and label in ('gk', 'goalkeeper'):
        return 'GK'
    return IP_ROLES.get((slot[3][0], label))


def uses_fm_weights(slot):
    return len(slot) > 16 and slot[16] == fm_role_weights.SOURCE


def published_role(slot, role):
    return uses_fm_weights(slot) and role in fm_role_weights.GROUPS


def role_weights(role, slot=()):
    return (fm_role_weights.WEIGHTS if published_role(slot, role) else ROLE_WEIGHTS)[role]


def role_score(raw, role, *, published=False):
    weights = fm_role_weights.WEIGHTS[role] if published else ROLE_WEIGHTS[role]
    unwanted = fm_role_weights.GROUPS[role][2] if published else ()
    total = 0.
    for attr, weight in weights.items():
        level = raw.get(attr)
        if not matchlab.valid(level):
            return None
        # The lowest displayed FM level is 1/20 (5/100). Preserve fractions above it.
        value = level if published else max(5, level)
        if attr in unwanted:
            value = max(1, 100 - level)
        total += weight * value
    return total / (fm_role_weights.TOTALS if published else ROLE_TOTALS)[role]


def role_breakdown(raw, slot):
    role = role_profile(slot)
    if role is None:
        return None
    score = role_score(raw, role, published=published_role(slot, role))
    if published_role(slot, role):
        keys, preferred, unwanted = fm_role_weights.GROUPS[role]
        return {'role': role, 'role_fit': score, 'role_share': 1, 'attributes': keys,
                'preferred_attributes': preferred, 'unwanted_attributes': unwanted, 'weight_source': fm_role_weights.SOURCE,
                'research_weights': {}, 'weights': fm_role_weights.WEIGHTS[role], 'score': score}
    return {'role': role, 'role_fit': score, 'role_share': 1, 'attributes': ROLE_ATTRIBUTES[role],
            'preferred_attributes': ROLE_PREFERRED[role], 'preferred_weight': PREFERRED_WEIGHT,
            'research_weights': ROLE_RESEARCH.get(role, {}), 'weights': ROLE_WEIGHTS[role], 'score': score}


def role_projections(player, shape, age):
    """Expose the unrounded /20 attribute levels that feed each role's potential score."""
    result = {}
    for slot in shape:
        role = role_profile(slot)
        if role is None or role in result:
            continue
        required = role_weights(role, slot)
        projected = matchlab.projected_attributes(player.raw, player.ca, player.pa, age, required)
        if projected is not None and all(matchlab.valid(projected.get(key)) for key in required):
            result[role] = {key: max(5, projected[key]) / 5 for key in required}
    return result


def tactical_score(raw, slot):
    if role := role_profile(slot):
        return role_score(raw, role, published=published_role(slot, role))
    score = matchlab.score(raw, slot[3][0])
    return score + foot_adjustment(raw, slot) if score is not None else None


def potential_fit(p, slot, age, model='matchlab'):
    """Project only the inputs to the assignment's current scoring model."""
    if model != 'matchlab':
        return None
    role = role_profile(slot)
    attributes = role_weights(role, slot) if role else matchlab.WEIGHTS[phases(slot)[0]]
    projected = matchlab.projected_attributes(p.raw, p.ca, p.pa, age, attributes)
    return tactical_score(projected, slot) if projected is not None else None


def profile(position, label):
    if label in ('TF', 'Target forward') and position == 'ST':
        return 'Target forward'
    if label in ('AP', 'DLP', 'Deep playmaker') and position in ('AMC', 'MC', 'DM'):
        return 'Playmaker'
    return POSITION_PROFILE[position]


def phase_score(p, position, label, model='matchlab'):
    if model == 'grf':
        return ratings.score(p.raw, position, p.ca)
    if model == 'matchlab':
        return matchlab.score(p.raw, position)
    if model != 'role':
        raise ValueError('Unknown rating model.')
    terms = PROFILES[profile(position, label)]
    if any(not 1 <= p.raw.get(a, 0) <= 100 for a in terms):
        return None
    return sum(p.raw[a] * w for a, w in terms.items()) / sum(terms.values()) * (1 if position == 'GK' else 1.2)


def minimum(position, threshold=None):
    return 20 if position == 'GK' else MINIMUM if threshold is None else threshold


def required_foot(slot):
    return slot[10] if len(slot) > 10 else None


def preferred_foot(slot):
    return slot[14] if len(slot) > 14 else None


def foot_rule(slot, model='matchlab'):
    if foot := required_foot(slot):
        return f'Requires a {foot}-footed player.'
    if foot := preferred_foot(slot):
        if model == 'matchlab' and role_profile(slot):
            return f'Prefers a {foot}-footed player. This preference is informational.'
        return f'Prefers a {foot}-footed player. A weaker or unverified {foot} foot costs {FOOT_PENALTY} raw point before world benchmarking.'
    return None


def matches_foot(raw, foot):
    left, right = raw.get('LeftFoot'), raw.get('RightFoot')
    if not (matchlab.valid(left) and matchlab.valid(right)):
        return None
    return left >= right if foot == 'left' else right >= left


def foot_adjustment(raw, slot, model='matchlab'):
    foot = preferred_foot(slot)
    if foot and not (model == 'matchlab' and role_profile(slot)) and matches_foot(raw, foot) is not True:
        return -FOOT_PENALTY
    return 0


def minimum_oop_familiarity(slot):
    return slot[11] if len(slot) > 11 else 0


def minimum_with_natural_partner(slot):
    return slot[12] if len(slot) > 12 else None


def ignores_familiarity(slot):
    return len(slot) > 15 and slot[15] is True and slot[3][0] != 'GK'


def keeper_only(p):
    return p.positions.get('GK') == 20 and not any(
        pos != 'GK' and p.positions.get(pos, 0) >= 15 for pos in matchlab.POSITIONS)


def familiarity_minima(slot, ip, op, ip_fam, op_fam, threshold):
    if ignores_familiarity(slot):
        return 0, 0
    ip_min = minimum(ip, threshold)
    op_min = minimum_oop_familiarity(slot)
    partner_min = minimum_with_natural_partner(slot)
    if partner_min is not None and ip != op:
        if op_fam == 20:
            ip_min = min(ip_min, partner_min)
        if ip_fam == 20:
            op_min = min(op_min, partner_min)
    return ip_min, op_min


def familiarity_rule(slot, threshold=None):
    if ignores_familiarity(slot):
        return None
    ip, op = phases(slot)
    rule = f'{ip} {minimum(ip, threshold)}/20'
    if oop_min := minimum_oop_familiarity(slot):
        rule += f' and {op} {oop_min}/20'
    if ip != op and (partner_min := minimum_with_natural_partner(slot)):
        rule += f', or 20/20 in either position and at least {partner_min}/20 in the other'
    return rule


def raw_foot_issue(raw, slot):
    foot = required_foot(slot)
    if foot is None:
        return None
    match = matches_foot(raw, foot)
    if match is None:
        return f'{slot[0]} requires a {foot}-footed player. Foot ratings are incomplete.'
    if not match:
        return f'{slot[0]} requires a {foot}-footed player.'
    return None


def foot_issue(p, slot):
    return raw_foot_issue(p.raw, slot)


def eligible_fit(p, slot, threshold=None, model='matchlab'):
    if ignores_familiarity(slot):
        return None if keeper_only(p) or foot_issue(p, slot) else fit(p, slot, model)
    ip, op = phases(slot)
    ip_fam, op_fam = p.positions.get(ip, 0), p.positions.get(op, 0)
    ip_min, op_min = familiarity_minima(slot, ip, op, ip_fam, op_fam, threshold)
    if ip_fam >= ip_min and op_fam >= op_min and not foot_issue(p, slot):
        return fit(p, slot, model)
    return None


def eligible(p, slot, threshold=None, model='matchlab'):
    return eligible_fit(p, slot, threshold, model) is not None


def fit(p, slot, model='matchlab'):
    if model == 'matchlab':
        return tactical_score(p.raw, slot)
    ip, _ = phases(slot)
    score = phase_score(p, ip, slot[1], model)
    return score + foot_adjustment(p.raw, slot, model) if score is not None else None


def shadow_striker(slot, model='matchlab'):
    return (model == 'matchlab' and phases(slot) == ('AMC', 'ST')
            and slot[1].lower() in ('ss', 'shadow striker'))


def assignments(p, slot, model='matchlab'):
    ip, op = phases(slot)
    details = [{'position': pos, 'role': role, 'familiarity': p.positions.get(pos, 0),
             'profile': matchlab.POSITIONS[pos] if model == 'matchlab' else profile(pos, role) if model == 'role' else model}
            for pos, role in ((ip, slot[1]), (op, slot[2]))]
    if shadow_striker(slot, model):
        details[1]['striker_meta'] = matchlab.score(p.raw, 'ST')
    return details


def explain(p, slot, model='matchlab', threshold=None):
    ip, op = phases(slot)
    breakdown = role_breakdown(p.raw, slot) if model == 'matchlab' else None
    value = breakdown['score'] if breakdown is not None else phase_score(p, ip, slot[1], model)
    adjustment = foot_adjustment(p.raw, slot, model)
    if value is not None:
        value += adjustment
    details = assignments(p, slot, model)
    required, oop_min = familiarity_minima(slot, ip, op, details[0]['familiarity'], details[1]['familiarity'], threshold)
    reasons = []
    if ignores_familiarity(slot) and keeper_only(p):
        reasons.append('Registered as a goalkeeper with no established outfield position.')
    if details[0]['familiarity'] < required:
        reasons.append(f'{ip} familiarity {details[0]["familiarity"]}/20 is below the selection minimum of {required}/20.')
    if value is None:
        reasons.append('Required IP attributes are missing or invalid.')
    if issue := foot_issue(p, slot):
        reasons.append(issue)
    warnings = []
    if adjustment:
        foot = preferred_foot(slot)
        reason = (f'The {foot} foot is weaker' if matches_foot(p.raw, foot) is False
                  else 'Foot ratings are incomplete')
        warnings.append(f'{reason}. The foot adjustment deducts {FOOT_PENALTY} raw point before world benchmarking.')
    if details[1]['familiarity'] < oop_min:
        reasons.append(f'OOP familiarity at {op} is {details[1]["familiarity"]}/20. {slot[0]} requires at least {oop_min}/20.')
    elif not ignores_familiarity(slot) and ip != op and details[1]['familiarity'] < minimum(op, threshold):
        warnings.append(f'Review OOP assignment at {op} ({details[1]["familiarity"]}/20).')
    if model == 'matchlab':
        warnings.extend(matchlab.warnings(p.raw, ip))
    return {'eligible': not reasons, 'reasons': reasons, 'warnings': warnings, 'phases': details,
            'foot_rule': foot_rule(slot, model), 'foot_adjustment': adjustment,
            'score_basis': ('role' if breakdown is not None else 'position') if model == 'matchlab' else model,
            'fit': value, 'model': model, 'minimum': required, 'role_breakdown': breakdown}


def maximum_assignment(values):
    """Rectangular Hungarian algorithm. Rows <= columns; returns column per row."""
    n = len(values)
    if not n:
        return []
    m = len(values[0])
    if m < n or any(len(row) != m for row in values):
        raise ValueError('Assignment needs a rectangular matrix with at least as many columns as rows.')
    u, v, p, way = [0] * (n + 1), [0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        mins, used = [float('inf')] * (m + 1), [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], float('inf'), 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = -values[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < mins[j]:
                        mins[j], way[j] = cur, j0
                    if mins[j] < delta:
                        delta, j1 = mins[j], j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    mins[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0], j0 = p[j1], j1
    answer = [-1] * n
    for j in range(1, m + 1):
        if p[j]:
            answer[p[j] - 1] = j - 1
    return answer


def assign(squad, shape, model='matchlab', pins=None, excluded=()):
    pins, excluded = pins or {}, set(excluded)
    by_key = {player_key(p): p for p in squad}
    result, claimed = {}, set()
    slots = {s[0]: s for s in shape}
    for sid, key in pins.items():
        if sid not in slots or key not in by_key:
            raise ValueError(f'Pinned player or slot {sid} is no longer present; clear this pin.')
        p = by_key[key]
        if key in excluded or key in claimed:
            raise ValueError('A pinned player cannot be unavailable or pinned twice in the same selection.')
        if not eligible(p, slots[sid], model=model):
            reason = ' '.join(explain(p, slots[sid], model)['reasons'])
            raise ValueError(f'{p.name} cannot be pinned at {sid}. {reason}')
        result[sid] = p
        claimed.add(key)
    remaining = [s for s in shape if s[0] not in result]
    pool = sorted((p for p in squad if player_key(p) not in excluded | claimed), key=lambda p: (-p.ca, p.address))
    # Fill as many slots as possible, then maximise total fit. Dummy columns leave holes.
    scores = [[eligible_fit(p, s, model=model) for p in pool] for s in remaining]
    # Float denominators are powers of two. A common denominator preserves every
    # score bit, including differences smaller than the displayed tenth of a point.
    scale = max((v.as_integer_ratio()[1] for row in scores for v in row if v is not None), default=1)
    ss_slots = {s[0] for s in remaining if shadow_striker(s, model) and not ignores_familiarity(s)}
    preferences = [(p.positions.get('ST', 0), matchlab.score(p.raw, 'ST') or -1)
                   for p in pool] if ss_slots else []
    ranks = {key: i for i, key in enumerate(sorted(set(preferences)), start=1)}
    # All secondary ranks across the team sum to less than one primary unit.
    stride = 1 + len(ss_slots) * len(ranks)
    values = []
    for slot, row in zip(remaining, scores):
        weights = []
        for j, score in enumerate(row):
            if score is None:
                weights.append(-1)
                continue
            num, den = score.as_integer_ratio()
            primary = 10000 * scale + num * (scale // den)
            secondary = ranks[preferences[j]] if slot[0] in ss_slots else 0
            weights.append(primary * stride + secondary)
        values.append(weights + [0] * len(remaining))
    for i, (slot, j) in enumerate(zip(remaining, maximum_assignment(values))):
        if j < len(pool) and values[i][j] > 0:
            result[slot[0]] = pool[j]
    return result
