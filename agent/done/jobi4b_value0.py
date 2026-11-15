"""Job i4 - who has no value stored (+564 == 0), and the market after excluding them."""
import sys, collections
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
r = server.ROSE
r.attach()
today = r.today(2025)
age = lambda p: today.year - p.dob.year if p.dob else None
at_club = [p for p in r.players if p.team_addr and p.name]
zero = [p for p in at_club if not p.value]
print("players at a club: %d, value 0: %d (%.1f%%)" % (len(at_club), len(zero), 100 * len(zero) / max(1, len(at_club))))
loaded = [p for p in at_club if manager.attributes_loaded(p)]
lz = [p for p in loaded if not p.value]
print("with attributes loaded: %d, value 0: %d" % (len(loaded), len(lz)))
print("value 0 by age:", sorted(collections.Counter(min(age(p) or 0, 30) for p in lz).items()))
print("value 0 by CA band:", sorted(collections.Counter((p.ca // 20) * 20 for p in lz).items()))
print("value 0, top clubs:", collections.Counter(p.club for p in lz).most_common(15))
print("CA 130+ at a club with value 0:", [(p.name, p.club, age(p)) for p in loaded if p.ca >= 130 and not p.value][:15])
print("\nexamples:")
for nm in ["Max Thompson", "Lakyle Samuel", "Jaydan Kamason", "Tyler Fredricson", "Prince Cissé", "Lewis Dobbie"]:
    for p in [x for x in r.players if x.name == nm][:1]:
        print("   %-18s %-5s age %s CA %s value %s wage %s expiry %s rep %s" % (nm, p.club, age(p), p.ca, p.value,
              p.wage, p.contract_expiry, p.reputation_current))

me = server.find_rose(manager.managers(r)); team = int(me["team"], 16)
a = manager.analyse(r, team, server.GAME_YEAR, own_club=True)
print("\n=== Rose Bot's recommendations for HOR ===  market", a.get("market"))
for b in a["buys"]:
    print("  %s (%s):" % (b["slot"], b["need"]))
    for t in b["targets"]:
        print("     %-24s %-9s %-4s age %2s CA %3s PA %3s asking %-7s wage %-5s rep %s" % (t["name"][:24],
              (t["club"] or "free")[:9], t.get("nation"), t["age"], t["ca"], t["pa"], t["bid"], t["wage"],
              next((x.reputation_current for x in r.players if x.address == t["address"]), None)))
print("  bargains:")
for t in a["bargains"][:10]:
    print("     %-24s %-9s %-4s age %2s CA %3s PA %3s asking %s" % (t["name"][:24], (t["club"] or "free")[:9],
          t.get("nation"), t["age"], t["ca"], t["pa"], t["bid"]))
for i in manager.instructions(a)[:8]:
    print("  -", (i.get("title") or "")[:100])
