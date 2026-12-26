"""Community positional Meta. Input attributes use the reader's common 1..100 scale."""
import json
import math
from bisect import bisect_right
from pathlib import Path

import development

DIRECTORY = Path(__file__).resolve().parents[2] / 'weights'
PROFILE = json.loads((DIRECTORY / 'community-2026-11-23.json').read_text(encoding='utf8'))
EVIDENCE = json.loads((DIRECTORY / 'harvestgreen-v4-home.json').read_text(encoding='utf8'))
POSITIONS = PROFILE['position_profiles']
WEIGHTS = {pos: PROFILE['profiles'][family] for pos, family in POSITIONS.items()}
LEVELS = EVIDENCE['levels']


def isotonic(values, counts):
    """Pool adjacent violating blocks, retaining their observation weights."""
    blocks = []
    for value, count in zip(values, counts, strict=True):
        blocks.append((value, count, 1))
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            right, nr, kr = blocks.pop()
            left, nl, kl = blocks.pop()
            blocks.append(((left * nl + right * nr) / (nl + nr), nl + nr, kl + kr))
    return [mean for mean, _, length in blocks for _ in range(length)]


def knots(record):
    if record['use_curve']:
        fitted = isotonic(record['home_delta'], EVIDENCE['fitted_level_n'])
        span = fitted[-1] - fitted[0]
        if span > 0:
            return [1 + 19 * ((v - fitted[0]) / span) for v in fitted]
    return None


CURVES = {a: curve for a, r in EVIDENCE['attributes'].items() if (curve := knots(r))}

# Unsmoothed observations, in percentage points, for the research disclosure.
# home_delta uses the common level-12 side as its baseline.
HOME_12_TO_16 = {a: 100 * EVIDENCE['attributes'][a]['home_delta'][LEVELS.index(16)]
                 for a in CURVES}


def valid(value):
    return type(value) in (int, float) and math.isfinite(value) and 1 <= value <= 100


def effective(raw_value, curve):
    x = max(1., raw_value / 5)
    if not curve:
        return x
    i = min(bisect_right(LEVELS, x) - 1, len(LEVELS) - 2)
    t = (x - LEVELS[i]) / (LEVELS[i + 1] - LEVELS[i])
    return curve[i] + t * (curve[i + 1] - curve[i])


def terms_for(position, linear):
    for a, w in WEIGHTS[position].items():
        yield a, w, None if linear or position == 'GK' else CURVES.get(a)


# Game records store bytes. Precompute exact evaluations at every byte to avoid
# fitting/interpolating repeatedly during world rankings. Fractional inputs use
# the same interpolation directly and are never rounded to a table index.
def compile_terms(position, linear):
    return [(a, weight, curve, tuple(weight * effective(v, curve) for v in range(101)))
            for a, weight, curve in terms_for(position, linear)]


TABLES = {(p, linear): compile_terms(p, linear) for p in POSITIONS for linear in (False, True)}
TOTALS = {p: sum(weights.values()) for p, weights in WEIGHTS.items()}


def score(raw, position, *, linear=False):
    total = 0.
    for attr, weight, curve, table in TABLES[position, linear]:
        value = raw.get(attr)
        if type(value) is int and 1 <= value <= 100:
            total += table[value]
        elif valid(value):
            total += weight * effective(value, curve)
        else:
            return None
    return 5 * total / TOTALS[position]


def projected_attributes(raw, ca, pa, age, attributes):
    """Apply expected development to the requested scoring inputs."""
    if any(type(n) not in (int, float) or not 1 <= n <= 200 for n in (ca, pa)):
        return None
    if pa <= ca:
        return raw
    if type(age) not in (int, float) or not 0 < age <= 120:
        return None
    # Ten projected ability points add one displayed level (five raw points).
    gain = (development.project_ability(ca, pa, age) - ca) / 2
    if gain == 0:
        return raw
    projected = raw.copy()
    for attr in attributes:
        value = raw.get(attr)
        if not valid(value):
            return None
        projected[attr] = value if attr in ('Determination', 'ImportantMatches', 'Pressure') else min(100, value + gain)
    return projected


def potential_score(raw, position, ca, pa, age):
    """Estimate future Meta in the given position using projected ability growth."""
    if position not in WEIGHTS:
        return None
    projected = projected_attributes(raw, ca, pa, age, WEIGHTS[position])
    return score(projected, position) if projected is not None else None


def best(raw, positions, *, scale_score=None):
    """Prefer scorable natural positions, then established outfield positions."""
    for lower in (20, 15):
        pool = []
        for pos in POSITIONS:
            if (positions.get(pos) or 0) < (20 if pos == 'GK' else lower):
                continue
            value = score(raw, pos)
            if scale_score is not None:
                value = scale_score(value, pos)
            if value is not None:
                pool.append((pos, value))
        if pool:
            return max(pool, key=lambda item: item[1])
    return None, None


def warnings(raw, position):
    result = []
    if position == 'MC':
        result.append('MC uses the defensive-midfield proxy.')
    if position != 'GK':
        wr = raw.get('WorkRate')
        if not valid(wr):
            result.append('Work Rate unavailable for suitability review.')
        elif wr < 45:
            result.append('Low Work Rate (below 9). Review suitability for this assignment.')
    return result


def contributions(raw, position):
    result = []
    denominator = sum(WEIGHTS[position].values())
    for attr, weight, curve in terms_for(position, False):
        value = raw.get(attr)
        level = max(1., value / 5) if valid(value) else None
        adjusted = effective(value, curve) if level is not None else None
        result.append(dict(attribute=attr, level=level, weight=weight, effective=adjusted,
                           method='Home win-rate curve' if curve else 'Linear',
                           points=5 * weight * adjusted / denominator if adjusted is not None else None))
    return result


def describe(raw, positions, *, scale_score=None):
    pos, value = best(raw, positions, scale_score=scale_score)
    scores = {p: score(raw, p) for p in POSITIONS}
    if scale_score is None:
        breakdown = {f: contributions(raw, p) for f, p in
                     {family: code for code, family in POSITIONS.items()}.items()}
    else:
        scores = {p: scale_score(s, p) for p, s in scores.items()}
        # Positions sharing weights can have different world leaders.
        breakdown = {p: contributions(raw, p) for p in POSITIONS}
        for p, terms in breakdown.items():
            for term in terms:
                term['points'] = scale_score(term['points'], p)
    return {'id': PROFILE['id'], 'label': PROFILE['label'], 'source': PROFILE['source'],
            'position': pos, 'score': value, 'families': POSITIONS,
            'contributions': breakdown, 'scores': scores,
            'warnings': warnings(raw, pos) if pos else []}
