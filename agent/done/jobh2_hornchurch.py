"""Job h2 - check the Rose Bot fix against the live save and try Hornchurch.

Uses the patched server.py from disk (find_rose, club_rows), then runs the
full manager analysis on the club Rose Bot runs, so any problem with a tiny
non-league squad shows up here rather than in the UI.
"""
import sys, time, traceback
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
r = server.ROSE
t0 = time.time(); r.attach()
print("attach %.0fs  date %s  players %d" % (time.time() - t0, r.game_date, len(r.players)))
ms = manager.managers(r)
rose = server.find_rose(ms)
print("find_rose ->", rose)
rows = server.club_rows()
print("club_rows: %d rows; first 4:" % len(rows))
for e in rows[:4]:
    print("   ", e)
if not (rose and rose["team"]):
    sys.exit("no Rose Bot with a club - stopping")
team = int(rose["team"], 16)
squad = [p for p in r.players if p.team_addr == team]
print("\nsquad read from memory: %d" % len(squad))
for p in sorted(squad, key=lambda p: -p.ca):
    print("   %-26s CA %3d PA %3d  attr-sum %4d  loaded=%s  pos=%s"
          % ((p.name or "?")[:26], p.ca, p.pa, sum(p.attributes.values()),
             manager.attributes_loaded(p),
             ",".join(k for k, v in p.positions.items() if v >= 15)))
try:
    fin = r.finance(team)
    print("\nfinance:", fin)
except Exception:
    traceback.print_exc()
print("\n=== manager.analyse ===")
try:
    t0 = time.time()
    a = manager.analyse(r, team, server.GAME_YEAR)
    print("took %.0fs" % (time.time() - t0))
    if a.get("error"):
        print("ERROR:", a["error"])
    else:
        print("%s squad %s  shape avg %s  XI avg %s" % (a.get("club"), a.get("squad_size"),
              a.get("shape_avg"), a.get("xi_avg")))
        for s in a.get("shape", []):
            print("   %-5s %-26s CA %s  role %s" % (s.get("slot"), (s.get("name") or "—")[:26],
                  s.get("ca"), s.get("role_score")))
        ins = manager.instructions(a)
        print("\ninstructions: %d" % len(ins))
        for i in ins[:12]:
            print("   -", (i.get("title") or "")[:110])
except Exception:
    traceback.print_exc()
