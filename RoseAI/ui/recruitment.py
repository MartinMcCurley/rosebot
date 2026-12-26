"""Transparent scouting preferences and acquisition-cost scenarios.

These are Rosebot models, not game probabilities or decoded role formulas.
"""
import json
import math

import selection
import engine

PROFILES = selection.PROFILES
ATTRIBUTES = set(engine.fm26.ATTRIBUTES + engine.fm26.PERSON_ATTRIBUTES)
NOTE = ('Recruitment score: 40% selected role attribute quality, or positional quality in a general search, '
        '20% PA/2, 15% age preference (100 at 18 or younger, minus 5/year), and '
        '25% cost score (100 / (1 + estimated commitment / cost benchmark)). '
        'PA is capacity, not predicted development. Costs assume the entered wage '
        'multiplier, years and extra-fee allowance; price acceptance and interest are unknown.')


def numeric(value, label, low, high):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{label} must be a number.') from None
    if isinstance(value, bool) or not math.isfinite(n) or not low <= n <= high:
        raise ValueError(f'{label} must be between {low:g} and {high:g}.')
    return n


def settings(query):
    model = query.get('rating', '')
    if model not in ('', 'custom') and model not in PROFILES:
        raise ValueError('Unknown scouting rating model.')
    weights = None
    if model == 'custom':
        try:
            weights = json.loads(query.get('weights', '{}'))
        except (ValueError, TypeError):
            raise ValueError('Custom weights must be a JSON object.') from None
        if not isinstance(weights, dict) or not weights or set(weights) - ATTRIBUTES:
            raise ValueError('Choose known attributes for the custom rating.')
        weights = {a: numeric(w, f'{a} weight', -10, 10) for a, w in weights.items()}
        weights = {a: w for a, w in weights.items() if w}
        if not weights:
            raise ValueError('At least one custom weight must be nonzero.')
    elif model:
        weights = dict(PROFILES[model])
    positions = {p for p, profile in selection.POSITION_PROFILE.items() if profile == model}
    if model == 'Target forward': positions = {'ST'}
    if model == 'Playmaker': positions |= {'MC', 'DM'}
    pos = query.get('pos', '')
    if pos and positions and pos not in positions:
        raise ValueError(f'{model} requires one of these positions: {", ".join(sorted(positions))}.')
    return {'model': model, 'weights': weights, 'positions': positions,
            'years': numeric(query.get('cost_years') or 3, 'Cost horizon', 1, 5),
            'wage_multiplier': numeric(query.get('wage_multiplier') or 1, 'Wage multiplier', .1, 5),
            'extras': numeric(query.get('extra_fees') or 0, 'Extra fees', 0, 1e9),
            'benchmark': numeric(query.get('cost_benchmark') or 10000000, 'Cost benchmark', 1, 1e12)}


def attribute_rating(raw, weights):
    if not weights or any(not 1 <= raw.get(a, 0) <= 100 for a in weights):
        return None
    # Negative weights favour low values (e.g. injury proneness).
    return sum(abs(w) * (raw[a] if w > 0 else 101-raw[a]) for a, w in weights.items()) / sum(abs(w) for w in weights.values())


def evaluate(player, row, config, explain=True):
    rating = attribute_rating(player.raw, config['weights'])
    fee, wage = row['value'], row['wage']
    annual = wage * config['wage_multiplier'] * 52 if wage is not None else None
    commitment = fee + annual * config['years'] + config['extras'] if fee is not None and annual is not None else None
    quality = row.get('raw_quality')
    components = {
        ('Role attribute quality' if row.get('quality_role') else 'Underlying attribute quality'): (quality, .4),
        'Potential capacity': (row['pa']/2 if row['pa'] is not None else None, .2),
        'Age preference': (max(0, 100-5*max(0,row['age']-18)) if row['age'] is not None else None, .15),
        'Cost efficiency': (100/(1+commitment/config['benchmark']) if commitment is not None else None, .25),
    }
    score = sum(value*weight for value, weight in components.values()) if all(v is not None for v,w in components.values()) else None
    return {'scout_rating': round(rating, 2) if rating is not None else None,
            'commitment': round(commitment, 2) if commitment is not None else None,
            'annual_wages': round(annual, 2) if annual is not None else None,
            'recruitment_score': round(score, 2) if score is not None else None,
            'score_breakdown': {name: {'score': round(value,2) if value is not None else None,
                                      'weight': weight, 'points': round(value*weight,2) if value is not None else None}
                                for name,(value,weight) in components.items()} if explain else None}
