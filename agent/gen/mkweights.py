"""Write Rose-bot's meta weights out as a Genie Scout rating file.

Run it from anywhere:  python agent/gen/mkweights.py

Since 10 September 2026 `RoseAI/ui/weights.py` is the source of truth and is
edited by hand: it holds GeorgeFloydOverdosed's Premier League 2.1 formula
verbatim (FM-Arena thread 15934, last edited 29 Aug 2026). This script no longer
generates it. It turns those weights into `weights/rosebot-meta.grf`, which
Genie Scout loads from its rating editor, so both tools rank on PL 2.1.

A .grf can only hold one number per attribute, so PL 2.1's two interaction
terms are flattened at a typical player - Natural Fitness 14, Aggression 10,
Dirtiness 8:

    Injury Proneness  -48 / (14 * 0.75)    = -4.6 per point
    Dirtiness         -32 * (10 * 0.1)     = -32  per point
    Aggression        10 - 32 * 0.1 * 8    = -15.6 per point

Genie Scout's editor only accepts 0..100 for Aggression, so that negative is
written as 0. Rose-bot itself computes both interactions exactly; this is only
the Genie Scout approximation. Each record is scaled so its top attribute is
100. Genie Scout has eleven position records and PL 2.1 has two formulas, so
every outfield record carries the same numbers. The keeper formula's CA term is
left out here as it is in Rose-bot.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))        # gen -> agent -> repo
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "ui"))

import grf       # noqa: E402
import weights   # noqa: E402

DST = os.path.join(ROOT, "weights", "rosebot-meta.grf")
AT = {"NaturalFitness": 14, "Aggression": 10, "Dirtiness": 8}


def flatten_outfield():
    w = dict(weights.PL21_OUTFIELD)
    w["InjuryProneness"] = -weights.INJURY_NUM / (AT["NaturalFitness"] * weights.INJURY_NF_SCALE)
    w["Dirtiness"] = -weights.DIRT_COEF * (AT["Aggression"] * weights.DIRT_AGGR_SCALE)
    w["Aggression"] = (weights.PL21_OUTFIELD["Aggression"]
                       - weights.DIRT_COEF * weights.DIRT_AGGR_SCALE * AT["Dirtiness"])
    return w


def to_record(w):
    top = max(v for v in w.values() if v > 0)
    rec = {a: round(100.0 * v / top) for a, v in w.items()}
    rec["Weight"] = 120
    return rec


outfield = to_record(flatten_outfield())
keeper = to_record(weights.PL21_GK)
ratings = {pos: (keeper if pos == "GK" else outfield) for pos in grf.POSITIONS}

os.makedirs(os.path.dirname(DST), exist_ok=True)
grf.write(DST, ratings)
back = grf.read(DST)["ratings"]
assert back["CentreBack"]["Pace"] == 100 and back["GK"]["Determination"] == 100
print("wrote", DST)
for name, rec in (("outfield", back["CentreBack"]), ("keeper", back["GK"])):
    shown = sorted(((a, v) for a, v in rec.items() if v and a != "Weight"),
                   key=lambda kv: -abs(kv[1]))
    print("  %-8s %s" % (name, ", ".join("%s %d" % kv for kv in shown)))
