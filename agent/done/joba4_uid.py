"""Are player uids unique? scored{} is keyed on uid, so a collision hands one
player another player's numbers."""
import collections, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine
r = engine.Rose(); r.attach()
c = collections.Counter(p.uid for p in r.players)
dup = [(u, n) for u, n in c.items() if n > 1]
print("players %d  distinct uids %d  colliding uids %d  extra records %d"
      % (len(r.players), len(c), len(dup), sum(n - 1 for _, n in dup)))
print("\nworst collisions:")
for u, n in sorted(dup, key=lambda x: -x[1])[:5]:
    print("  uid %d x%d:" % (u, n))
    for p in [p for p in r.players if p.uid == u][:6]:
        print("     0x%x  %-26s CA%4d PA%4d  club=%s" % (p.address, (p.name or "-")[:26], p.ca, p.pa, p.club))
# and the specific player that looked wrong
for nm in ("Kosi", "Kanta Doi"):
    for p in r.players:
        if p.name and nm in p.name:
            print("\n%s: uid=%d CA=%d PA=%d addr=0x%x" % (p.name, p.uid, p.ca, p.pa, p.address))
sc = {x["uid"]: x for x in r.scored()}
print("\nscored rows: %d  (from %d players)" % (len(sc), len(r.players)))
for nm in ("Kosi", "Kanta Doi"):
    for p in r.players:
        if p.name and nm in p.name:
            row = sc.get(p.uid)
            print("  %-22s -> scored row says name=%s ca=%s pa=%s projected=%s"
                  % (p.name, row and row["name"], row and row["ca"], row and row["pa"],
                     row and row["projected"]))
