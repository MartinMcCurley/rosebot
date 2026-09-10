import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, server, collections
r = server.ROSE; r.attach()
print("players:", len(r.players))
by = collections.Counter(p.club for p in r.players if p.club)
print("distinct clubs seen:", len(by))
for uid in (2002131583, 29179241, 28122642, 29232937):
    p = next((x for x in r.players if x.uid == uid), None)
    if p: print("  ", p)
mun = [p for p in r.players if p.club == "MUN"]
print("\nManchester United squad: %d players" % len(mun))
for p in sorted(mun, key=lambda x:-x.ca)[:14]:
    print("   CA %3d PA %3d %-26s %-10s wage %-8s %s"
          % (p.ca, p.pa, p.name, "/".join(p.natural_positions) or "-",
             p.wage if p.wage else "-", p.contract_expiry))
