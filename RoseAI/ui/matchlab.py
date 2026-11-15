"""Versioned Study 13b comparison index, separate from the user's GRF."""
import json
import math
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / 'weights' / 'matchlab-13b.json'
PROFILE = json.loads(PATH.read_text(encoding='utf-8'))
POSITIONS = PROFILE['position_profiles']
WEIGHTS = {pos: {a: w for a, w in PROFILE['profiles'][family].items() if w > 0}
           for pos, family in POSITIONS.items()}


def valid(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and 1 <= value <= 100


def score(raw, position):
    """0-100 attribute index; preserve sub-precision and reject missing data."""
    terms = WEIGHTS[position]
    if any(not valid(raw.get(a)) for a in terms):
        return None
    return sum(max(5.0, raw[a]) * w for a, w in terms.items()) / sum(terms.values())


def best(raw, positions):
    """Prefer natural positions; established positions only if none are scorable."""
    pool = [(pos, value) for pos in POSITIONS if positions.get(pos, 0) >= 15
            and (value := score(raw, pos)) is not None]
    natural = [item for item in pool if positions[item[0]] == 20]
    return max(natural or pool, key=lambda item: item[1], default=(None, None))


def warnings(raw, position):
    result = []
    if position != 'GK':
        wr = raw.get('WorkRate')
        if not valid(wr):
            result.append('Work Rate unknown: the below-9 suitability check is unavailable.')
        elif max(1, wr / 5) < 9:
            result.append('Work Rate below 9: review suitability; the linear study weights do not model this floor.')
    if any(valid(raw.get(a)) and raw[a] / 5 < 9 for a in ('Acceleration', 'Pace') if a in WEIGHTS[position]):
        result.append('Speed below 9: the linear index may understate the downside in this range.')
    return result


def describe(raw, positions):
    pos, value = best(raw, positions)
    return {'id': PROFILE['id'], 'label': PROFILE['label'], 'source': PROFILE['source'],
            'position': pos, 'score': round(value, 2) if value is not None else None,
            'scores': {p: round(s, 2) if (s := score(raw, p)) is not None else None for p in POSITIONS},
            'warnings': warnings(raw, pos) if pos else []}
