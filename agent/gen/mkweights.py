"""Generate RoseAI/ui/weights.py from the FM26 attribute weights document.

Run it from anywhere:  python agent/gen/mkweights.py [path-to-weights.html]

Paths resolve from this file rather than being absolute, so the repo can live
wherever it likes. The weights document is kept outside the repo because it is
research rather than code; override the default with an argument or with
ROSEBOT_WEIGHTS_HTML.
"""

import html
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))        # gen -> agent -> repo

DEFAULT_SRC = os.path.join(os.path.dirname(os.path.dirname(ROOT)),
                           "fm", "FM26-attribute-weights.html")
SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ROSEBOT_WEIGHTS_HTML") or DEFAULT_SRC)
DST = os.path.join(ROOT, "RoseAI", "ui", "weights.py")

if not os.path.exists(SRC):
    raise SystemExit(
        "weights document not found at %s\n"
        "Pass the path as an argument or set ROSEBOT_WEIGHTS_HTML." % SRC)

NAME = {
    "Acceleration": "Acceleration", "Pace": "Pace", "Agility": "Agility",
    "Jumping Reach": "JumpingReach", "Stamina": "Stamina", "Balance": "Balance",
    "Strength": "Strength", "Natural Fitness": "NaturalFitness",
    "Work Rate": "WorkRate", "Anticipation": "Anticipation",
    "Concentration": "Concentration", "Determination": "Determination",
    "Composure": "Composure", "Aggression": "Aggression", "Decisions": "Decisions",
    "Positioning": "Positioning", "Off The Ball": "OffTheBall", "Marking": "Marking",
    "Teamwork": "Teamwork", "Vision": "Vision", "Flair": "Flair",
    "Bravery": "Bravery", "Leadership": "Leadership", "Dribbling": "Dribbling",
    "Finishing": "Finishing", "Long Shots": "LongShots", "Heading": "Heading",
    "Passing": "Passing", "First Touch": "FirstTouch", "Technique": "Technique",
    "Tackling": "Tackling", "Crossing": "Crossing", "Corners": "Corners",
    "Free Kick Taking": "FreeKicks", "Long Throws": "LongThrows",
    "Penalty Taking": "PenaltyTaking", "Pressure": "Pressure",
    "Consistency": "Consistency", "Important Matches": "ImportantMatches",
    "Reflexes": "Reflexes", "Aerial Reach": "AerialReach",
    "One On Ones": "OneOnOnes", "Handling": "Handling",
    "Command Of Area": "CommandOfArea", "Communication": "Communication",
    "Kicking": "Kicking", "Rushing Out": "RushingOut", "Punching": "TendencyToPunch",
    "Throwing": "Throwing", "Eccentricity": "Eccentricity",
}

# Knap's key-attribute lists, transcribed from his FM26 post. Used as a FLOOR:
# anything he names for a position gets at least KNAP_FLOOR, never less than
# whatever the measured table already gives it. Everything he does not name is
# left exactly as measured.
KNAP_FLOOR = 10
GENERAL = ["Acceleration", "Pace", "Agility", "WorkRate", "Anticipation",
           "Strength", "Balance", "Dribbling", "JumpingReach", "Determination",
           "Stamina", "Concentration"]
KNAP = {
    "DR": GENERAL, "DL": GENERAL,
    "DC": ["Acceleration", "Pace", "JumpingReach", "WorkRate", "Agility",
           "Anticipation", "Strength", "Determination", "Stamina", "Concentration"],
    "WBR": GENERAL, "WBL": GENERAL, "DM": GENERAL,
    "MR": GENERAL, "ML": GENERAL,
    "MC": GENERAL + ["Vision"],
    "AMR": GENERAL, "AML": GENERAL,
    "AMC": GENERAL + ["Vision"],
    "ST": GENERAL,
}
KNAP_GK = ["Reflexes", "Agility", "Anticipation", "AerialReach", "Acceleration",
           "OneOnOnes", "ImportantMatches", "Concentration"]

s = open(SRC, encoding="utf-8").read()
tabs = re.findall(r"<table.*?</table>", s, re.S)
def cells(r):
    return [html.unescape(re.sub("<[^>]*>", " ", c)).strip()
            for c in re.findall(r"<t[hd].*?</t[hd]>", r, re.S)]

rows = [cells(r) for r in re.findall(r"<tr.*?</tr>", tabs[0], re.S)]
pos = rows[0][2:-1]
table, conf = {}, {}
for r in rows[1:]:
    if len(r) < 3 or r[0] not in NAME:
        continue
    try:
        vals = [int(v) for v in r[2:-1]]
    except ValueError:
        continue
    table[NAME[r[0]]] = dict(zip(pos, vals))
    conf[NAME[r[0]]] = r[1]

gkrows = [cells(r) for r in re.findall(r"<tr.*?</tr>", tabs[1], re.S)]
gk = {}
for r in gkrows[1:]:
    if len(r) == 2 and r[0] in NAME and r[1].isdigit():
        gk[NAME[r[0]]] = int(r[1])

# apply the Knap floor
adjust = []
out = {}
for pcode in pos:
    w = {}
    for attr, cols in table.items():
        v = cols[pcode]
        if attr in KNAP.get(pcode, []) and v < KNAP_FLOOR:
            adjust.append((pcode, attr, v, KNAP_FLOOR))
            v = KNAP_FLOOR
        if v:
            w[attr] = v
    out[pcode] = dict(sorted(w.items(), key=lambda kv: (-kv[1], kv[0])))

gkout = {}
for attr, v in gk.items():
    if attr in KNAP_GK and v < KNAP_FLOOR:
        adjust.append(("GK", attr, v, KNAP_FLOOR))
        v = KNAP_FLOOR
    if v:
        gkout[attr] = v
gkout = dict(sorted(gkout.items(), key=lambda kv: (-kv[1], kv[0])))

buf = io.StringIO()
W = buf.write
W('"""Match-engine attribute weights for FM26 26.3.\n\n')
W("GENERATED - do not hand-edit. Rebuild with agent/gen/mkweights.py, which\n")
W("reads the FM26 attribute weights document and applies the Knap floor\n")
W("below. Edit the HTML or this generator, not the output.\n\n")
W("These weights answer a different question from the old engine.ROLES dicts.\n")
W("Those asked what a good footballer looks like. These ask what the FM26 match\n")
W("engine actually rewards, which is not the same thing and in places is the\n")
W("opposite of it. Crossing, Decisions, Marking, Positioning, Off The Ball,\n")
W("Teamwork, Bravery and Leadership all measure at or below the noise floor and\n")
W("are weighted zero here; Crossing is worse than useless because its response\n")
W("is non-monotonic, so weighting it actively mis-ranks wingers.\n\n")
W("Scale: 0-100 per column, normalised so each position's top attribute is 100.\n")
W("Sources are FM-Arena's FM24 attribute test (~9,000 matches per attribute)\n")
W("re-scaled by the FM26 tier changes, the 26.1.3 engine notes, and\n")
W("harvestgreen22's 2026 goalkeeper re-test for the GK column.\n\n")
W("KNAP FLOOR. Where Knap's FM26 key-attribute list names an attribute for a\n")
W("position and the measured table gives it less than %d, it is lifted to %d.\n"
  % (KNAP_FLOOR, KNAP_FLOOR))
W("Two independent sources agreeing is worth a small weight; it is never\n")
W("allowed to override a measured number that is already higher. Everything\n")
W("Knap does not name keeps its measured value, including the zeros.\n")
W("Lifted by the floor:\n")
for pcode, attr, was, now in adjust:
    W("    %-4s %-18s %d -> %d\n" % (pcode, attr, was, now))
W('"""\n\n')

W("# Attribute names are the keys used by rose_scanner.fm26.ATTRIBUTES.\n")
W("# Pressure lives at record +763 and only became readable in September 2026;\n")
W("# it is the single highest-value hidden attribute in the table.\n\n")
W("POSITION_WEIGHTS = {\n")
for pcode in pos:
    W("    %-7s: {\n" % ('"%s"' % pcode))
    line = "       "
    for attr, v in out[pcode].items():
        piece = ' "%s": %d,' % (attr, v)
        if len(line) + len(piece) > 78:
            W(line + "\n")
            line = "       "
        line += piece
    W(line + "\n    },\n")
W("}\n\n")

W("GK_WEIGHTS = {\n")
line = "   "
for attr, v in gkout.items():
    piece = ' "%s": %d,' % (attr, v)
    if len(line) + len(piece) > 78:
        W(line + "\n")
        line = "   "
    line += piece
W(line + "\n}\n\n")

W('''
# Filters, not weights. These move results more than most attributes but do not
# belong in a weighted mean - a player either clears them or he is not a target.
#
#   Pressure          the largest hidden-attribute effect measured, 27.1% win
#                     rate across its range, and sharply non-linear: two thirds
#                     of the damage happens between 1 and 6. A threshold, not a
#                     gradient, so filter rather than weight it.
#   InjuryProneness   a 15/15 player with proneness 1 performs like a 20/20
#                     player with proneness 20.
#   Professionalism   Knap lists it as a key attribute; the measured table
#                     treats it as a development gate. Both agree it is a floor.
#   Determination     same - a gate on growth, not on match day.
#   NaturalFitness    squad-wide floor; aim for a third of the squad at 14+.
#
# Values are on the 1-20 displayed scale.
FILTERS = {
    "Pressure": (8, None),
    "InjuryProneness": (None, 10),
    "Professionalism": (8, None),
    "Determination": (6, None),
    "NaturalFitness": (7, None),
}

# Set-piece-heavy or big-man-up-top variant of the ST column. Jumping Reach was
# worth +14 goals a season in testing, most of it from set pieces. Acceleration
# and Pace stay at 100 regardless - a slow target man still loses.
TARGET_FORWARD = {"JumpingReach": 85, "Heading": 30, "Strength": 25}


def weights_for(position, target_man=False):
    """Weights for an FM position code (GK, DR, DC, ... ST)."""
    if position == "GK":
        return dict(GK_WEIGHTS)
    w = dict(POSITION_WEIGHTS[position])
    if target_man and position == "ST":
        w.update(TARGET_FORWARD)
    return w
''')

open(DST, "w", encoding="utf-8").write(buf.getvalue())
print("wrote", DST, len(buf.getvalue()), "bytes")
print("floor lifted %d entries:" % len(adjust))
for a in adjust:
    print("   ", a)
