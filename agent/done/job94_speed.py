import sys, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, manager, tactic
r = engine.Rose()
t0=time.time(); ok=r.attach(); dt=time.time()-t0
print("attach ok=%s  %.1fs  (was 62.8s)  players=%d  date=%s  managers=%d"
      % (ok, dt, len(r.players), r.game_date, len(r.human_managers)))
print("error:", r.error)
mg = manager.managers(r)
for m in mg: print("   %-22s -> %s" % (m["name"], m["club"]))
rose = next((m for m in mg if "rose" in m["name"].lower()), None)
t0=time.time(); an=manager.analyse(r, int(rose["team"],16)); dt2=time.time()-t0
print("\nanalyse %.1fs  %s squad %d  XI %s  formation %s (match=%s)"
      % (dt2, an["club"], an["squad_size"], an["xi_avg"],
         an["formation"].get("memory_shape"), an["formation"].get("match")))
print("depth %d/%d  buys %d  loans %d  sells %d"
      % (an["depth"]["covered"], an["depth"]["slots"], len(an["buys"]), len(an["loans"]), len(an["sells"])))
