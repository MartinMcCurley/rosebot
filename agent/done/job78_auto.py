import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
r = server.ROSE; r.attach()
print("game date:", r.game_date, " players:", len(r.players))
print("human manager instances:", len(r.human_managers))
ms = manager.managers(r)
for m in ms:
    print("   %-22s -> %s" % (m["name"], m["club"]))
rose = next((m for m in ms if "rose" in m["name"].lower()), None)
print("\nAUTO-DETECTED Rose Bot club:", rose)
if rose and rose["team"]:
    a = manager.analyse(r, int(rose["team"], 16))
    print("\n%s squad %d  shape avg CA %.1f  XI avg %.1f" % (a["club"], a["squad_size"], a["shape_avg"], a["xi_avg"]))
    print("\n%-5s %-5s %-5s %-26s %4s %4s %5s  %s" % ("slot","IP","OOP","player","CA","PA","role","pos"))
    for s in a["shape"]:
        print("%-5s %-5s %-5s %-26s %4d %4d %5.1f  %s"
              % (s["slot"], s["in_poss"], s["out_poss"], (s["name"] or "—")[:26],
                 s["ca"], s["pa"], s["role_score"], s["positions"]))
