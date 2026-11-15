"""Explicit selection policy and exact assignment, independent of request state."""
import hashlib
import ratings
import matchlab

MODEL_VERSION = 'phase-v2'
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


def player_key(p):
    """Addresses change on reload; UID alone is not unique in FM."""
    identity = f'{p.uid}|{p.dob}|{getattr(p, "full_name", None) or p.name}'
    return hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]


def phases(slot):
    return slot[3][0], slot[9][0] if len(slot) > 9 and slot[9] else slot[3][0]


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


def eligible(p, slot, threshold=15, model='matchlab'):
    ip, op = phases(slot)
    return (p.positions.get(ip, 0) >= threshold and
            all(phase_score(p, pos, label, model) is not None for pos, label in ((ip, slot[1]), (op, slot[2]))))


def fit(p, slot, model='matchlab'):
    ip, op = phases(slot)
    a, b = phase_score(p, ip, slot[1], model), phase_score(p, op, slot[2], model)
    if a is None or b is None:
        return 0.0
    ip_factor = ratings.familiarity_factor(p.positions.get(ip, 0))
    # A defensive movement is not a second natural-position requirement.
    # Same-position phases retain the original familiarity multiplier.
    op_factor = ip_factor if ip == op else .75 + .25 * ratings.familiarity_factor(p.positions.get(op, 0))
    return (a * ip_factor + b * op_factor) / 2


def explain(p, slot, model='matchlab', threshold=15):
    ip, op = phases(slot)
    details = []
    for i, (pos, label) in enumerate(((ip, slot[1]), (op, slot[2]))):
        score = phase_score(p, pos, label, model)
        fam = p.positions.get(pos, 0)
        factor = ratings.familiarity_factor(fam) if i == 0 or ip == op else .75 + .25 * ratings.familiarity_factor(fam)
        details.append({'position': pos, 'role': label, 'attribute_score': round(score, 2) if score is not None else None,
                        'familiarity': fam, 'factor': round(factor, 4),
                        'adjusted': round(score * factor, 2) if score is not None else None,
                        'profile': ('ratings.grf' if model == 'grf' else
                                    'Match Lab 13b: ' + matchlab.POSITIONS[pos] if model == 'matchlab'
                                    else profile(pos, label))})
    reasons, warnings = [], []
    if p.positions.get(ip, 0) < threshold:
        reasons.append(f'{ip} familiarity {p.positions.get(ip, 0)}/20 is below {threshold}/20.')
    if any(d['attribute_score'] is None for d in details):
        reasons.append('Required attributes are missing; no score is invented.')
    if ip != op and p.positions.get(op, 0) < 15:
        warnings.append(f'Defensive phase: {op} familiarity {p.positions.get(op, 0)}/20. Review positioning, tackling and work rate in FM.')
    if model == 'matchlab':
        warnings.extend(dict.fromkeys(w for pos in (ip, op) for w in matchlab.warnings(p.raw, pos)))
    return {'eligible': not reasons, 'reasons': reasons, 'warnings': warnings, 'phases': details,
            'fit': round(fit(p, slot, model), 2), 'model': model}


def maximum_assignment(values):
    """Rectangular Hungarian algorithm. Rows <= columns; returns column per row."""
    n = len(values)
    if not n:
        return []
    m = len(values[0])
    if m < n or any(len(row) != m for row in values):
        raise ValueError('Assignment needs a rectangular matrix with at least as many columns as rows.')
    u, v, p, way = [0.] * (n + 1), [0.] * (m + 1), [0] * (m + 1), [0] * (m + 1)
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
            raise ValueError(f'{p.name} does not meet the attacking-position or attribute requirements for {sid}.')
        result[sid] = p
        claimed.add(key)
    remaining = [s for s in shape if s[0] not in result]
    pool = sorted((p for p in squad if player_key(p) not in excluded | claimed), key=lambda p: (-p.ca, p.address))
    # Fill as many slots as possible, then maximise total fit. Dummy columns leave holes.
    values = [[10000 + fit(p, s, model) if eligible(p, s, model=model) else -1000000 for p in pool]
              + [0.] * len(remaining) for s in remaining]
    for i, (slot, j) in enumerate(zip(remaining, maximum_assignment(values))):
        if j < len(pool) and values[i][j] > 0:
            result[slot[0]] = pool[j]
    return result
