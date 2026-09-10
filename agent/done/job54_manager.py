import sys, json, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
r = server.ROSE
t0=time.time(); r.attach(); print("attached %d players in %.1fs" % (len(r.players), time.time()-t0))
mun = None
best = {}
for p in r.players:
    if p.club == "MUN" and p.team_addr:
        best[p.team_addr] = best.get(p.team_addr, 0) + 1
mun = max(best, key=best.get)
print("Man Utd senior team 0x%x (%d players)\n" % (mun, best[mun]))
t0=time.time(); a = manager.analyse(r, mun); print("analysed in %.1fs\n" % (time.time()-t0))
print("club %s  squad %d  XI avg CA %.1f  wage bill %s/wk  position %s of %d"
      % (a["club"], a["squad_size"], a["xi_avg"], f"{a['wage_bill']:,}", a["position"], len(a["table"])))
print("\n=== best XI vs the division ===")
print("%-5s %-26s %4s %4s %4s %8s %8s  %s" % ("slot","player","CA","PA","age","median","gap","role score"))
for s in a["slots"]:
    print("%-5s %-26s %4d %4d %4s %8.0f %8.1f  %.1f"
          % (s["slot"], (s["player"] or "-")[:26], s["ca"], s["pa"], s["age"], s["league_median"], s["gap"], s["role_score"]))
print("\n=== table (top 8) ===")
for row in a["table"][:8]:
    print("   %-8s XI avg %5.1f %s" % (row["club"], row["xi_avg"], "<-- YOU" if row.get("you") else ""))
print("\n=== ROSE BOT INSTRUCTIONS ===")
for i in manager.instructions(a):
    print("\n[%s] %s" % (i["kind"].upper(), i["title"]))
    print("   " + i["body"])
