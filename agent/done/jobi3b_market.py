"""Job i3 - Hornchurch's market after the asking-price and work-permit changes."""
import sys, time, collections, statistics
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
import fm26
r = server.ROSE
r.attach()
me = server.find_rose(manager.managers(r)); team = int(me["team"], 16)
squad = [p for p in r.players if p.team_addr == team]
our_rep = manager.squad_reputation(squad)
budget = r.finance(team)
print("HOR squad rep %s  budget %s" % (our_rep, budget))
print("market_nations ->", manager.market_nations(r, team, our_rep))

print("\n=== nationality codes (top 30) ===")
cnt = collections.Counter(p.nation_addr for p in r.players)
for n, c in cnt.most_common(30):
    print("   %-4s %-24s %6d" % (manager.nation_code(r, n), fm26.read_text(r.read_at, n + fm26.OFF_N_NAME), c))

print("\n=== English clubs: squad reputation by competition ===")
teams = collections.defaultdict(list)
for p in r.players:
    if p.team_addr:
        teams[p.team_addr].append(p)
comps = collections.defaultdict(list)
for t, sq in teams.items():
    if len(sq) < 11 or manager.club_nation_code(r, t) != "ENG":
        continue
    comps[sq[0].comp_addr].append((manager.squad_reputation(sq), sq[0].club))
rows = []
for c, lst in comps.items():
    if len(lst) < 6:
        continue
    reps = [x[0] for x in lst]
    rows.append((statistics.median(reps), min(reps), max(reps), len(lst), [x[1] for x in sorted(lst, key=lambda x: x[0])[-4:]]))
for med, lo, hi, n, ex in sorted(rows, reverse=True)[:14]:
    print("   median %5d  range %5d-%5d  teams %2d  e.g. %s" % (med, lo, hi, n, ex))
print("   HOR's own competition:", sorted(comps.get(squad[0].comp_addr, []), key=lambda x: x[0]))

allowed = manager.market_nations(r, team, our_rep)[1]
today = r.today(2025)
def yl(p):
    return round((p.contract_expiry - today).days / 365.25, 1) if p.contract_expiry else None
print("\n=== named players ===")
for nm in ["Tommaso Del Lungo", "Jonathan Lawson", "Dan Carter", "Cole Fleming", "Kai Torres"]:
    for p in [x for x in r.players if x.name == nm][:1]:
        ok, why = manager.signable(p, manager.asking_price(p), our_rep, budget, yl(p),
                                   manager.nation_code(r, p.nation_addr), allowed)
        print("   %-20s %-7s %-4s asking %-8s -> %s" % (nm, p.club, manager.nation_code(r, p.nation_addr),
              manager.asking_price(p), "OK" if ok else why))

print("\n=== the market funnel (attributes loaded, age <= 30, not ours) ===")
why_n = collections.Counter(); ok_n = 0; free_ok = 0
for p in r.players:
    if p.team_addr == team or not p.name or not manager.attributes_loaded(p):
        continue
    if not p.dob or today.year - p.dob.year > 30:
        continue
    ok, why = manager.signable(p, manager.asking_price(p), our_rep, budget, yl(p),
                               manager.nation_code(r, p.nation_addr), allowed)
    if ok:
        ok_n += 1; free_ok += (not p.team_addr)
    else:
        why_n[why.split(" - ")[0].split(" against")[0].split(" ")[-1] if "work permit" not in why else "work permit"] += 1
print("   signable: %d (of which free agents %d)" % (ok_n, free_ok))
for k, v in why_n.most_common(8):
    print("   rejected %-14s %d" % (k, v))

print("\n=== Rose Bot's recommendations for HOR ===")
a = manager.analyse(r, team, server.GAME_YEAR, own_club=True)
print("market:", a.get("market"))
for b in a["buys"]:
    print("  %s (%s):" % (b["slot"], b["need"]))
    for t in b["targets"]:
        print("     %-24s %-9s %-4s age %2s CA %3s PA %3s asking %s wage %s" % (t["name"][:24], (t["club"] or "free")[:9],
              t.get("nation"), t["age"], t["ca"], t["pa"], t["bid"], t["wage"]))
print("  bargains:")
for t in a["bargains"][:10]:
    print("     %-24s %-9s %-4s age %2s CA %3s PA %3s asking %s" % (t["name"][:24], (t["club"] or "free")[:9],
          t.get("nation"), t["age"], t["ca"], t["pa"], t["bid"]))
for i in manager.instructions(a)[:8]:
    print("  -", (i.get("title") or "")[:100])
