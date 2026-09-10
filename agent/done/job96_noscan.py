"""Job 96 - can we get the date and the managers WITHOUT sweeping the heap?

Two candidates:
  a) the packed date sits at record +932 in 39% of records - take the mode
  b) db::TEAM may hold a pointer back to its manager, which would make the
     42-second manager sweep disappear entirely (we already have every team
     address from the club resolution)
"""
import collections, sys, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, fm26

VALID = lambda a: 0x10000000000 < a < 0x7FF000000000
r = engine.Rose()
print("attach:", r.attach(), "players", len(r.players), "date", r.game_date)
h = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, r.pid)
rd = lambda a, n: r._read(h, a, n)

# ---------------------------------------------------------------- (a) date
t0 = time.time()
c = collections.Counter()
for pl in r.players:
    v = int.from_bytes(rd(pl.address + 932, 4) or b"\0" * 4, "little")
    yr, doy = v >> 16, v & 0xFFFF
    if 1990 <= yr <= 2200 and 1 <= doy <= 366:
        c[(yr, doy)] += 1
print("\n(a) date from record +932 in %.1fs" % (time.time() - t0))
for (yr, doy), n in c.most_common(4):
    import datetime as dt
    d = dt.date(yr, 1, 1) + dt.timedelta(days=doy - 1)
    print("    %s  x%d" % (d, n))
print("    swept answer was %s" % r.game_date)

# ------------------------------------------------------------ (b) managers
mgr_by_team = {}
for a in r.human_managers:
    team, club = r.manager_club(a)
    if team:
        mgr_by_team[team] = (a, club)
print("\n(b) %d human managers, %d with a team" % (len(r.human_managers), len(mgr_by_team)))
for team, (a, club) in mgr_by_team.items():
    blob = rd(team, fm26.TEAM_SIZE)
    hits = [o for o in range(0, len(blob) - 8, 8)
            if int.from_bytes(blob[o:o + 8], "little") == a]
    print("    team 0x%x (%s) -> manager 0x%x found at offsets %s" % (team, club, a, hits))

# if a common offset exists, does it identify humans across all teams?
teams = {pl.team_addr for pl in r.players if VALID(pl.team_addr)}
print("\n    %d distinct teams in the save" % len(teams))
common = None
sets = []
for team, (a, club) in mgr_by_team.items():
    blob = rd(team, fm26.TEAM_SIZE)
    sets.append({o for o in range(0, len(blob) - 8, 8)
                 if int.from_bytes(blob[o:o + 8], "little") == a})
if sets:
    common = set.intersection(*sets)
print("    offsets that work for EVERY human manager:", sorted(common) if common else "none")
engine.k32.CloseHandle(h)
