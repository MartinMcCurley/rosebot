"""Job b9 - run the rebuilt engine on Celtic and show old against new.

Three things to check and one to watch:
  - does the budget read match the Recruitment Budgets screen (5,000,000 and
    25,000 a week)
  - does the depth chart still make sense once the meta score, not current
    ability, picks the team
  - do the targets now fit inside the money

and the one to watch: whether ranking on a CA-independent score puts academy
players ahead of internationals. If it does, that shows up here as a first
choice with a low CA and a high meta.
"""

import os
import sys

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


def money(n):
    if n is None:
        return "-"
    for unit, div in (("M", 1_000_000), ("K", 1_000)):
        if abs(n) >= div:
            return "%.1f%s" % (n / div, unit)
    return str(n)


rose = engine.Rose()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
print("attached: %d players, game date %s" % (len(rose.players), rose.game_date))

team = None
for m in manager.managers(rose):
    print("manager: %s -> %s" % (m["name"], m["club"]))
    if m["club"] == "Celtic":
        team = int(m["team"], 16)
if team is None:
    squad = [p for p in rose.players if p.club == "Celtic"]
    team = squad[0].team_addr if squad else None
if team is None:
    raise SystemExit("no Celtic team address")

fin = rose.finance(team)
print("\n=== budget, read from db::CLUB_FINANCE ===")
if fin:
    for k, v in fin.items():
        print("  %-26s %s" % (k, money(v)))
    print("  screen said: 5.0M transfer, 25.0K p/w available, 658K p/w committed")
else:
    print("  could not read finance")

squad = [p for p in rose.players if p.team_addr == team]
print("\nclub reputation proxy (median rep of best XI): %d"
      % manager.squad_reputation(squad))

print("\n=== depth chart: who the meta score picks, against who CA picks ===")
print("%-5s %-24s %4s %5s %5s | %-24s %4s   %s"
      % ("slot", "meta pick", "CA", "meta", "old", "CA pick", "CA", "flags"))
for slot in manager.SHAPE:
    sid, positions = slot[0], slot[3]
    cands = [p for p in squad
             if manager.eligible(p, positions, 10) and manager.attributes_loaded(p)]
    if not cands:
        print("%-5s (nobody eligible)" % sid)
        continue
    new = max(cands, key=lambda p: manager.slot_rating(p, slot))
    old = max(cands, key=lambda p: (p.ca or 0) * manager._fam_factor(
        manager.familiarity(p, positions)))
    flags = engine.filter_fails(new)
    print("%-5s %-24s %4d %5.1f %5.1f | %-24s %4d   %s"
          % (sid, (new.name or "?")[:24], new.ca,
             manager.slot_fit(new, slot),
             engine.role_score(new, slot[4]),
             (old.name or "?")[:24], old.ca,
             "; ".join(flags) if flags else ""))

a = manager.analyse(rose, team, game_year=(rose.game_date or __import__("datetime").date(2032, 6, 30)).year)
print("\n=== what it will now spend ===")
print("  fee cap      %s   (budget %s + sales %s)"
      % (money(a["fee_cap"]), money((a.get("budget") or {}).get("transfer_budget")),
         money(a["sale_income"])))
print("  wage cap     %s per week" % money(a["wage_cap"]))
print("  reference fee %s" % money(a["reference_fee"]))

print("\n=== targets ===")
for s in a["buys"]:
    print("\n  %s (%s, %s) - league median %s, gap %s"
          % (s["slot"], s["need"], s["role"], s["league_median"], s["gap"]))
    if not s["targets"]:
        print("     nothing affordable and signable")
    for t in s["targets"]:
        print("     %-24s %-10s CA %3d meta %5.1f  bid %-7s wage %-7s  P%s Pr%s Am%s Lo%s %s"
              % ((t["name"] or "?")[:24], (t["club"] or "-")[:10], t["ca"], t["meta"],
                 money(t["bid"]), money(t["wage"]),
                 t["pressure"], t["professionalism"], t["ambition"], t["loyalty"],
                 ("FLAGS " + "; ".join(t["flags"])) if t["flags"] else ""))

print("\n=== best value in the game, inside the money ===")
for t in a["bargains"][:8]:
    print("  %-24s %-10s %-4s CA %3d meta %5.1f  bid %-7s wage %-7s"
          % ((t["name"] or "?")[:24], (t["club"] or "-")[:10], t["slot"], t["ca"],
             t["meta"], money(t["bid"]), money(t["wage"])))
print("\ndone")
