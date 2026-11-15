"""Job h3 - Rose Bot's own tactic at Hornchurch, against what memory reads.

1. What the game's saved tactics for HOR decode to (the detection).
2. The analysis with Rose Bot's declared tactic (own_club=True, the new default).
3. The same squad against the best saved tactic, for comparison.
4. A club that is not Rose Bot's still defaults to its own saved tactic.
"""
import sys, time, traceback
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager, tactic
r = server.ROSE
t0 = time.time(); r.attach()
print("attach %.0fs  date %s  players %d" % (time.time() - t0, r.game_date, len(r.players)))
me = server.find_rose(manager.managers(r))
print("Rose Bot:", me)
team = int(me["team"], 16)

print("\n=== 1. saved tactics at HOR, as memory reads them ===")
for t in tactic.for_team(r, team):
    shp = tactic.derive_shape(t)
    print("   #%s %-10s count %s keepers %s  -> %s" % (t["index"], t["name"], t["count"], t["keepers"],
          [s[0] for s in shp] if shp else "not a full eleven"))

def show(a, label):
    print("\n=== %s ===" % label)
    if a.get("error"):
        print("ERROR", a["error"]); return
    print("source %s | %s | index %r" % (a["shape_source"], a["shape_name"], a["tactic_index"]))
    print("formation note:", (a.get("formation") or {}).get("note"))
    print("dropdown:", [(t.get("index"), t.get("name"), t.get("fit"), t.get("active")) for t in a["tactics"] if t.get("usable")])
    print("%-4s %-4s %-4s %-26s %4s  %-5s  %s" % ("slot", "IP", "OOP", "first choice", "CA", "meta", "backup"))
    for s in a["shape"]:
        print("%-4s %-4s %-4s %-26s %4s  %-5s  %s" % (s["slot"], s["in_poss"], s["out_poss"],
              (s["name"] or "-")[:26], s["ca"], s.get("meta"), s.get("backup") or "-"))
    print("instructions:")
    for i in manager.instructions(a)[:10]:
        print("   -", (i.get("title") or "")[:110])

try:
    show(manager.analyse(r, team, server.GAME_YEAR, own_club=True), "2. HOR with Rose Bot's tactic (default)")
    saved = [t for t in tactic.rank_tactics(r, team, [p for p in r.players if p.team_addr == team], lambda s: 0) if t["usable"]]
    if saved:
        show(manager.analyse(r, team, server.GAME_YEAR, tactic_index=saved[0]["index"], own_club=True),
             "3. HOR against saved tactic #%s" % saved[0]["index"])
    rows = server.club_rows()
    other = next(e for e in rows if not e.get("manager"))
    a = manager.analyse(r, int(other["team"], 16), server.GAME_YEAR)
    print("\n=== 4. %s (not Rose Bot's): source %s, %s ===" % (other["club"], a.get("shape_source"), a.get("shape_name")))
except Exception:
    traceback.print_exc()
