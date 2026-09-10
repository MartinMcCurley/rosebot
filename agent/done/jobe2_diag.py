"""Job e2 - why did the shape fall back, and why is nobody the future.

jobe1 came back with Celtic's slot ids (DCL/DCC/CML) at Arsenal, which means
use_shape() got DEFAULT_SHAPE, and with 0 of 11 positions having a prospect.
Both need the actual reason, not a guess.
"""

import datetime as dt
import os
import sys
import traceback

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
import tactic      # noqa: E402

rose = engine.Rose()
if not rose.attach():
    raise SystemExit(rose.error)
team = club = None
for m in manager.managers(rose):
    if m["name"] == "Rose Bot" and m.get("team"):
        team, club = int(m["team"], 16), m["club"]
print("%s, team 0x%x, %s" % (club, team, rose.game_date))
today = rose.game_date or dt.date(2032, 6, 30)
squad = [p for p in rose.players if p.team_addr == team]
print("squad %d" % len(squad))

print("\n=== does the tactic still decode ===")
try:
    tacs = tactic.for_team(rose, team)
    print("  for_team -> %d tactics" % len(tacs))
    for t in tacs:
        sh = tactic.derive_shape(t)
        print("     [%d] %-6s count=%2d keepers=%d -> derive_shape %s"
              % (t["index"], t["name"], t["count"], t["keepers"],
                 ("%d slots: %s" % (len(sh), ",".join(x[0] for x in sh))) if sh else "None"))
except Exception:
    traceback.print_exc()

print("\n=== what rank_tactics does ===")
try:
    def fit_of(shape):
        used, total = set(), 0.0
        for slot in shape:
            best, val = None, -1.0
            for p in squad:
                if p.address in used or not manager.attributes_loaded(p):
                    continue
                if not manager.eligible(p, slot[3], 10):
                    continue
                v = manager.slot_fit(p, slot)
                if v > val:
                    best, val = p, v
            if best is not None:
                used.add(best.address)
                total += val
        return total / max(1, len(shape))

    ranked = tactic.rank_tactics(rose, team, squad, fit_of)
    for e in ranked:
        print("     %s" % e)
except Exception:
    traceback.print_exc()

print("\n=== what analyse actually used ===")
a = manager.analyse(rose, team, today.year)
print("  shape_source %s  shape_name %s  tactic_index %s"
      % (a.get("shape_source"), a.get("shape_name"), a.get("tactic_index")))
print("  slots: %s" % ", ".join(s["slot"] for s in a["shape"]))
if a.get("tactics"):
    for t in a["tactics"][:4]:
        print("     %s" % t)

print("\n=== why nobody is the future ===")


def age_of(p):
    if not p.dob:
        return None
    return today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))


chart, used = manager.depth_chart(squad)
for slot in manager.SHAPE:
    sid = slot[0]
    ahead = [p for p, _ in chart.get(sid, [])]
    bar = max([p.pa or 0 for p in ahead], default=0)
    elig = [p for p in squad
            if p.address not in used and manager.eligible(p, slot[3], 10)
            and manager.attributes_loaded(p) and p.name]
    young = [p for p in elig if (age_of(p) or 99) <= manager.FUTURE_MAX_AGE]
    ceiling = [p for p in young if (p.pa or 0) > bar]
    room = [p for p in ceiling if (p.pa or 0) - (p.ca or 0) >= manager.FUTURE_MIN_HEADROOM]
    best_young = sorted(young, key=lambda p: -(p.pa or 0))[:2]
    print("  %-6s bar PA %3d | eligible %3d  under-%d %2d  clear the bar %2d  with headroom %2d"
          % (sid, bar, len(elig), manager.FUTURE_MAX_AGE, len(young), len(ceiling), len(room)))
    if young and not room:
        print("           best young available: %s"
              % ", ".join("%s (%d, PA %d, CA %d)"
                          % (p.name, age_of(p), p.pa, p.ca) for p in best_young))
print("\ndone")
