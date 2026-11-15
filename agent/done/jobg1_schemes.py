"""Job g1 - who moves now the meta score is the Premier League 2.1 formula.

On 10 September 2026 the meta score became GeorgeFloydOverdosed's PL 2.1
formula (see weights.py). This ranks every player with loaded attributes
before and after, per position, and shows the Rose Bot squad's order both ways.

  before  the table-plus-Knap-floor weights as they were this morning (embedded)
  after   engine.meta_score, i.e. PL 2.1

Writes results/g1_schemes.json and prints a readable summary.
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "ui"))
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "src", "rose_scanner"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import engine      # noqa: E402
import manager     # noqa: E402

BEFORE = json.loads('{"DR":{"Pace":100,"Acceleration":96,"JumpingReach":37,"WorkRate":34,"Pressure":33,"Agility":31,"Dribbling":22,"Stamina":20,"Anticipation":19,"Concentration":19,"Consistency":16,"Balance":14,"Determination":12,"Strength":12,"ImportantMatches":10,"FirstTouch":7,"LongShots":7,"Finishing":6,"Passing":6,"Composure":5,"Heading":5,"NaturalFitness":4,"Tackling":3,"Technique":3,"Corners":1,"FreeKicks":1},"DC":{"Pace":100,"Acceleration":93,"JumpingReach":48,"WorkRate":35,"Pressure":32,"Agility":31,"Concentration":19,"Anticipation":18,"Stamina":17,"Consistency":16,"Dribbling":14,"Strength":14,"Balance":13,"Determination":12,"ImportantMatches":10,"FirstTouch":6,"Heading":6,"LongShots":4,"NaturalFitness":4,"Passing":4,"Composure":3,"Finishing":3,"Tackling":3,"Technique":2},"DL":{"Pace":100,"Acceleration":96,"JumpingReach":37,"WorkRate":34,"Pressure":33,"Agility":31,"Dribbling":22,"Stamina":20,"Anticipation":19,"Concentration":19,"Consistency":16,"Balance":14,"Determination":12,"Strength":12,"ImportantMatches":10,"FirstTouch":7,"LongShots":7,"Finishing":6,"Passing":6,"Composure":5,"Heading":5,"NaturalFitness":4,"Tackling":3,"Technique":3,"Corners":1,"FreeKicks":1},"WBR":{"Acceleration":100,"Pace":100,"WorkRate":38,"JumpingReach":37,"Agility":33,"Pressure":33,"Dribbling":30,"Anticipation":21,"Stamina":21,"Concentration":18,"Consistency":17,"Balance":15,"Strength":13,"Determination":12,"LongShots":12,"Finishing":11,"ImportantMatches":11,"Passing":10,"Composure":8,"FirstTouch":7,"Heading":7,"Technique":5,"NaturalFitness":4,"Tackling":2,"Corners":1,"FreeKicks":1},"WBL":{"Acceleration":100,"Pace":100,"WorkRate":38,"JumpingReach":37,"Agility":33,"Pressure":33,"Dribbling":30,"Anticipation":21,"Stamina":21,"Concentration":18,"Consistency":17,"Balance":15,"Strength":13,"Determination":12,"LongShots":12,"Finishing":11,"ImportantMatches":11,"Passing":10,"Composure":8,"FirstTouch":7,"Heading":7,"Technique":5,"NaturalFitness":4,"Tackling":2,"Corners":1,"FreeKicks":1},"DM":{"Pace":100,"Acceleration":97,"JumpingReach":41,"WorkRate":39,"Pressure":33,"Agility":32,"Dribbling":24,"Anticipation":20,"Concentration":19,"Consistency":17,"Stamina":16,"Balance":14,"Determination":12,"Strength":12,"LongShots":11,"ImportantMatches":10,"Finishing":9,"FirstTouch":7,"Passing":7,"Composure":6,"Heading":6,"NaturalFitness":4,"Technique":4,"Tackling":2,"Corners":1,"FreeKicks":1},"MR":{"Acceleration":100,"Pace":96,"JumpingReach":39,"Dribbling":37,"Agility":33,"Pressure":33,"WorkRate":31,"LongShots":28,"Finishing":25,"Anticipation":22,"Consistency":17,"Stamina":17,"Concentration":16,"Balance":15,"Passing":13,"Strength":13,"Determination":11,"ImportantMatches":11,"Composure":10,"Heading":8,"FirstTouch":7,"Technique":6,"NaturalFitness":4,"Corners":1,"FreeKicks":1,"Tackling":1},"MC":{"Acceleration":100,"Pace":98,"JumpingReach":38,"WorkRate":35,"Agility":33,"Pressure":33,"Dribbling":32,"LongShots":25,"Finishing":23,"Anticipation":21,"Concentration":17,"Consistency":17,"Balance":15,"Stamina":15,"Strength":13,"Determination":12,"ImportantMatches":11,"Passing":11,"Vision":10,"Composure":9,"FirstTouch":7,"Heading":7,"Technique":5,"NaturalFitness":4,"Tackling":2,"Corners":1,"FreeKicks":1},"ML":{"Acceleration":100,"Pace":96,"JumpingReach":39,"Dribbling":37,"Agility":33,"Pressure":33,"WorkRate":31,"LongShots":28,"Finishing":25,"Anticipation":22,"Consistency":17,"Stamina":17,"Concentration":16,"Balance":15,"Passing":13,"Strength":13,"Determination":11,"ImportantMatches":11,"Composure":10,"Heading":8,"FirstTouch":7,"Technique":6,"NaturalFitness":4,"Corners":1,"FreeKicks":1,"Tackling":1},"AMR":{"Acceleration":100,"Pace":92,"Dribbling":43,"LongShots":37,"Agility":36,"JumpingReach":33,"Finishing":32,"Pressure":32,"WorkRate":28,"Anticipation":23,"Consistency":17,"Balance":16,"Passing":16,"Concentration":15,"Strength":14,"Composure":13,"Stamina":13,"Determination":11,"ImportantMatches":10,"Heading":9,"Technique":8,"FirstTouch":7,"NaturalFitness":4,"Corners":2,"FreeKicks":2,"Tackling":1},"AMC":{"Acceleration":100,"Pace":92,"Dribbling":43,"LongShots":40,"Finishing":34,"Agility":32,"Pressure":32,"JumpingReach":31,"WorkRate":28,"Anticipation":23,"Consistency":17,"Balance":16,"Passing":16,"Concentration":15,"Strength":14,"Composure":13,"Stamina":13,"Determination":11,"ImportantMatches":10,"Vision":10,"Heading":9,"Technique":8,"FirstTouch":7,"NaturalFitness":4,"Corners":2,"FreeKicks":2,"Tackling":1},"AML":{"Acceleration":100,"Pace":92,"Dribbling":43,"LongShots":37,"Agility":36,"JumpingReach":33,"Finishing":32,"Pressure":32,"WorkRate":28,"Anticipation":23,"Consistency":17,"Balance":16,"Passing":16,"Concentration":15,"Strength":14,"Composure":13,"Stamina":13,"Determination":11,"ImportantMatches":10,"Heading":9,"Technique":8,"FirstTouch":7,"NaturalFitness":4,"Corners":2,"FreeKicks":2,"Tackling":1},"ST":{"Acceleration":100,"Pace":91,"JumpingReach":51,"Dribbling":45,"Finishing":41,"Agility":32,"Pressure":32,"LongShots":31,"WorkRate":28,"Anticipation":23,"Consistency":17,"Passing":17,"Balance":16,"Concentration":14,"Strength":14,"Composure":13,"Stamina":13,"Heading":12,"Determination":11,"ImportantMatches":10,"Technique":8,"FirstTouch":7,"NaturalFitness":4,"Corners":2,"FreeKicks":2,"Tackling":1}}')

GROUPS = {"DC": ["DC"], "FB": ["DR", "DL"], "WB": ["WBR", "WBL"], "DM": ["DM"],
          "MC": ["MC"], "W": ["MR", "ML", "AMR", "AML"], "AMC": ["AMC"], "ST": ["ST"]}
WCODE = {"DC": "DC", "FB": "DR", "WB": "WBR", "DM": "DM", "MC": "MC", "W": "AMR",
         "AMC": "AMC", "ST": "ST"}


def before(p, code):
    w = BEFORE[code]
    return sum(p.raw.get(a, 0) * k for a, k in w.items()) / sum(w.values())


def ranks(vals):
    order = sorted(range(len(vals)), key=lambda i: -vals[i])
    r = [0] * len(vals)
    for pos, i in enumerate(order):
        r[i] = pos + 1
    return r


def spearman(a, b):
    n = len(a)
    ra, rb = ranks(a), ranks(b)
    d2 = sum((x - y) ** 2 for x, y in zip(ra, rb))
    return round(1 - 6 * d2 / (n * (n * n - 1)), 3) if n > 2 else None


t0 = time.time()
rose = engine.Rose()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
today = rose.game_date
print("attach %.1fs, %d players, %s" % (time.time() - t0, len(rose.players), today))
team = club = None
for m in manager.managers(rose):
    if m["name"] == "Rose Bot" and m.get("team"):
        team, club = int(m["team"], 16), m["club"]
pool = [p for p in rose.players if p.name and manager.attributes_loaded(p)]
print("players with attributes loaded: %d; Rose Bot runs %s" % (len(pool), club))


def age_of(p):
    if not p.dob or not today:
        return None
    return today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))


out = {"game_date": str(today), "club": club, "groups": {}}
for g, codes in GROUPS.items():
    code = WCODE[g]
    elig = [p for p in pool if manager.eligible(p, codes, 15)]
    rows = [{"name": p.name, "club": p.club, "age": age_of(p), "ca": p.ca,
             "mine": p.team_addr == team, "addr": "0x%x" % p.address,
             "before": round(before(p, code), 2),
             "after": round(engine.meta_score(p, code), 2)} for p in elig]
    rb, ra = ranks([r["before"] for r in rows]), ranks([r["after"] for r in rows])
    for r, x, y in zip(rows, rb, ra):
        r["rank_before"], r["rank_after"] = x, y
    top_b = sorted(rows, key=lambda r: r["rank_before"])[:15]
    top_a = sorted(rows, key=lambda r: r["rank_after"])[:15]
    risers = sorted([r for r in rows if r["rank_after"] <= 100],
                    key=lambda r: r["rank_after"] - r["rank_before"])[:10]
    fallers = sorted([r for r in rows if r["rank_before"] <= 100],
                     key=lambda r: r["rank_before"] - r["rank_after"])[:10]
    mine = sorted([r for r in rows if r["mine"]], key=lambda r: r["rank_after"])
    A = {r["addr"] for r in sorted(rows, key=lambda r: r["rank_before"])[:50]}
    B = {r["addr"] for r in sorted(rows, key=lambda r: r["rank_after"])[:50]}
    out["groups"][g] = {
        "n": len(rows),
        "spearman_before_after": spearman([r["before"] for r in rows], [r["after"] for r in rows]),
        "spearman_ca_before": spearman([r["before"] for r in rows], [r["ca"] for r in rows]),
        "spearman_ca_after": spearman([r["after"] for r in rows], [r["ca"] for r in rows]),
        "top50_kept": len(A & B), "top_before": top_b, "top_after": top_a,
        "risers": risers, "fallers": fallers, "mine": mine}
    G = out["groups"][g]
    print("\n=== %s  n=%d  rank corr before/after %.3f  CA corr %.3f -> %.3f  top-50 kept %d"
          % (g, G["n"], G["spearman_before_after"], G["spearman_ca_before"],
             G["spearman_ca_after"], G["top50_kept"]))
    print("  top 10 after            club   age  CA   after  (rank before)")
    for r in top_a[:10]:
        print("  %-22s %-6s %3s %4d  %5.1f  (%d)" % (r["name"][:22], (r["club"] or "")[:6],
              r["age"], r["ca"], r["after"], r["rank_before"]))
    if mine:
        print("  %s players here:" % club)
        for r in mine:
            print("    %-22s  rank %4d -> %4d   meta %.1f -> %.1f" % (
                r["name"][:22], r["rank_before"], r["rank_after"], r["before"], r["after"]))

with open(os.path.join(ROOT, "agent", "results", "g1_schemes.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("\nwrote results/g1_schemes.json in %.1fs" % (time.time() - t0))
