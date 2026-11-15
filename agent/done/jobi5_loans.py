"""Job i5 - Hornchurch's loan options and the instruction cards."""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
r = server.ROSE
r.attach()
me = server.find_rose(manager.managers(r)); team = int(me["team"], 16)
import time; t0 = time.time()
a = manager.analyse(r, team, server.GAME_YEAR, own_club=True)
print("analyse %.1fs  squad rep %s  wage headroom %s" % (time.time() - t0, a["club_reputation"], (a.get("budget") or {}).get("wage_headroom")))
print("\n=== loans in ===")
for x in a["loans_in"]:
    print("  %-4s %-24s %-7s %-4s age %2s CA %3s PA %3s meta %5s wage %-5s rank %3s club rep %s" % (x["slot"], x["name"][:24],
          (x["club"] or "")[:7], x["nation"], x["age"], x["ca"], x["pa"], x["meta"], x["wage"], x["club_rank"], x["club_rep"]))
print("\n=== buys ===")
for b in a["buys"]:
    print("  %s (%s): %s" % (b["slot"], b["need"], [(t["name"], t["club"] or "free", t["ca"]) for t in b["targets"]]))
print("\n=== cards ===")
for i in manager.instructions(a):
    print("  [%s] %s" % (i["kind"], i["title"]))
    if i["kind"] == "loan-in":
        print("        ", i["body"][:400])
