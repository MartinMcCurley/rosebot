# Legacy PL2.1 reference/export only. Active ratings are in ratings.py and weights/ratings.grf.
"""Match-engine attribute weights for FM26: the Premier League 2.1 formula.

SOURCE OF TRUTH, hand-maintained. Since 10 September 2026 Rose-bot rates
players with GeorgeFloydOverdosed's "Premier League 2.1 weights", copied
verbatim from the first post of FM-Arena thread 15934 ("Summary of recent
findings for optimal play in FM24 & FM26", last edited 29 August 2026), where
it is published as an FMST26 custom metric. Martin chose it over everything
else: the FM26 weights document, the Knap floor, and the December 2025 Genie
Scout file by the same author are no longer used anywhere.

What that means in practice:

- ONE formula for every outfield position. The tests behind it change an
  attribute for the whole team at once, so they do not measure positions.
  Which slot a player is picked for is decided by positional familiarity
  (manager.slot_fit), not by the weights.
- Two terms interact, and are computed exactly rather than approximated:
      - injury_proneness * (48 / (natural_fitness * 0.75))
      - dirtiness * 32 * (aggression * 0.1)    alongside  + aggression * 10
  so Natural Fitness softens Injury Proneness, and Aggression only pays when
  Dirtiness is below about 3.
- The keeper formula ends in "- ca * 9.80". That term is DROPPED: the meta
  score is CA-independent by design (Martin's decision), and CA is already
  Rose-bot's tiebreak.

Scale. The published formula works on the 1-20 scale and divides by 113.2
(outfield) or 84.5 (keeper). Rose-bot feeds it the stored 1..100 attributes
divided by 5, so the sub-point precision FM hides still separates players, and
reports 100 * formula / formula_for_a_perfect_player: 100 is 20 in every
rewarded attribute with Injury Proneness and Dirtiness at 1. A player on 10
across the board scores about 48, much as he did under the old weights, so the
existing thresholds in server.py keep their meaning.
"""

# Attribute names are the keys of rose_scanner.fm26 ATTRIBUTES and
# PERSON_ATTRIBUTES. Coefficients are per point on the 1-20 scale, verbatim.

PL21_OUTFIELD = {
    "Acceleration": 90.5, "Pace": 94, "JumpingReach": 43, "Pressure": 17,
    "Dribbling": 14.3, "WorkRate": 66.5, "Agility": 16.0, "Anticipation": 40,
    "Composure": 26, "Stamina": 50, "Consistency": 14.05,
    "Determination": 43.5, "Balance": 14.25, "Strength": 5.0,
    "Concentration": 45, "Finishing": 2.0, "ImportantMatches": 10.1,
    "NaturalFitness": 6.45, "Professionalism": 15.0, "Ambition": 2.0,
    "Loyalty": 1.0, "Aggression": 10, "Vision": 0.5, "LeftFoot": 6,
    "RightFoot": 5,
}
PL21_OUTFIELD_DIVISOR = 113.2
# - injury_proneness * (INJURY_NUM / (natural_fitness * INJURY_NF_SCALE))
INJURY_NUM, INJURY_NF_SCALE = 48, 0.75
# - dirtiness * DIRT_COEF * (aggression * DIRT_AGGR_SCALE)
DIRT_COEF, DIRT_AGGR_SCALE = 32, 0.1

PL21_GK = {
    "AerialReach": 28.68, "CommandOfArea": 15.69, "FirstTouch": 16.99,
    "Passing": 10.46, "Reflexes": 86, "Concentration": 82.35,
    "Determination": 88.89, "WorkRate": 38.68, "Acceleration": 15.03,
    "Balance": 10.46, "Agility": 32.68, "JumpingReach": 14.30,
    "NaturalFitness": 10.46, "Pace": 28.30, "Stamina": 32.68,
    "Strength": 10.46, "Technique": 15.69, "Pressure": 15.03,
    "Professionalism": 9.80, "Flair": 49.02, "InjuryProneness": -49.02,
    "Vision": 25, "Dirtiness": -16.34,
    # "- ca * 9.80" deliberately omitted - see the docstring
}
PL21_GK_DIVISOR = 84.5

# Every FM position code Rose-bot scores. All outfield codes share one formula.
OUTFIELD_POSITIONS = ["DR", "DC", "DL", "WBR", "WBL", "DM", "MR", "MC", "ML",
                      "AMR", "AMC", "AML", "ST"]
POSITION_WEIGHTS = {p: PL21_OUTFIELD for p in OUTFIELD_POSITIONS}
GK_WEIGHTS = PL21_GK


def _v(values, attr):
    """An attribute on the 1-20 scale, clamped the way FM displays it."""
    return min(20.0, max(1.0, values.get(attr, 5) / 5.0))


def pl21(raw, gk=False):
    """The Premier League 2.1 number exactly as published, from 1..100 raw values."""
    if gk:
        return sum(k * _v(raw, a) for a, k in PL21_GK.items()) / PL21_GK_DIVISOR
    s = sum(k * _v(raw, a) for a, k in PL21_OUTFIELD.items())
    s -= _v(raw, "InjuryProneness") * (
        INJURY_NUM / (_v(raw, "NaturalFitness") * INJURY_NF_SCALE))
    s -= _v(raw, "Dirtiness") * DIRT_COEF * (_v(raw, "Aggression") * DIRT_AGGR_SCALE)
    return s / PL21_OUTFIELD_DIVISOR


def _perfect(gk):
    best = {a: 100 for a in (PL21_GK if gk else PL21_OUTFIELD)}
    best.update({"InjuryProneness": 5, "Dirtiness": 5, "NaturalFitness": 100})
    return pl21(best, gk)


PERFECT_OUTFIELD = _perfect(False)
PERFECT_GK = _perfect(True)


def score(raw, position):
    """0-100 meta score for an FM position code (GK, DR, DC, ... ST)."""
    gk = position == "GK"
    return max(0.0, 100.0 * pl21(raw, gk) / (PERFECT_GK if gk else PERFECT_OUTFIELD))


def weights_for(position):
    """The linear coefficients for a position (the interaction terms are not
    linear and live in pl21). For display and the Genie Scout export."""
    return dict(GK_WEIGHTS if position == "GK" else PL21_OUTFIELD)


# Filters, not weights. A player either clears these or he is not a target.
# They are gates Rose-bot applies on top of the score, and PL 2.1's own thread
# argues for the same kind of absolute floor (Professionalism 8 in particular).
#
#   Pressure          sharply non-linear; most of the damage is between 1 and 6
#   InjuryProneness   PL 2.1 already charges for it; this keeps the worst out
#   Professionalism   a gate on development as well as a weight
#   Determination     a gate on growth
#   NaturalFitness    squad-wide floor
#
# Values are on the 1-20 displayed scale.
FILTERS = {
    "Pressure": (8, None),
    "InjuryProneness": (None, 10),
    "Professionalism": (8, None),
    "Determination": (6, None),
    "NaturalFitness": (7, None),
}
