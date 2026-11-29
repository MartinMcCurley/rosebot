"""Historical comparison using the user's Genie Scout coefficient file.

The GRF stores coefficients, not Genie's complete proprietary rating algorithm.
We use its signed linear sum, normalized against perfect attributes, multiplied
by the record's Weight/100. Negative coefficients penalize high values. No PL2.1
interactions are added. A Weight of 120 permits a maximum of 120, not 100.
The familiarity helper here reproduces older reports. Current Meta uses matchlab.py.
"""
from pathlib import Path
import grf

PATH = Path(__file__).resolve().parents[2] / 'weights' / 'ratings.grf'
PROFILE = grf.read(PATH)
RECORDS = PROFILE['ratings']
POSITION_WEIGHTS = {p: grf.weights_for(RECORDS, p) for p in grf.FROM_FM}


def score(raw, position, ca=0):
    rec = RECORDS[grf.FROM_FM[position]]
    terms = POSITION_WEIGHTS[position]
    missing = [a for a in terms if not 1 <= raw.get(a, 0) <= 100]
    if missing:
        return None  # unknown attributes must never earn an invented rating
    total = sum(w * max(1.0, raw[a] / 5.0) for a, w in terms.items())
    ceiling = sum(w * (20 if w > 0 else 1) for w in terms.values())
    ca_weight = rec.get('CurrentAbility', 0)
    if ca_weight:
        if not 1 <= ca <= 200:
            return None
        total += ca_weight * ca / 10.0
        ceiling += ca_weight * 20
    return max(0.0, total / ceiling * rec['Weight']) if ceiling > 0 else None


def familiarity_factor(value):
    """Monotone familiarity adjustment; no credit for other positions."""
    return min(20, max(0, value)) / 20.0


def fit(raw, positions, position, ca=0):
    value = score(raw, position, ca)
    return value * familiarity_factor(positions.get(position, 0)) if value is not None else None
