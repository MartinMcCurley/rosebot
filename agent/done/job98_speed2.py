import sys, time, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, manager, tactic
r = engine.Rose()
t0=time.time(); ok=r.attach(); dt=time.time()-t0
print("ATTACH %.1fs  (was 62.8s)  ok=%s players=%d date=%s managers=%d"
      % (dt, ok, len(r.players), r.game_date, len(r.human_managers)))
print("error:", r.error, " phase:", r.phase, r.phase_pct)
for m in manager.managers(r): print("   %-22s -> %s" % (m["name"], m["club"]))
# and through the real server, with the status poll the UI now uses
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8818), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8818"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=900).read())
seen=[]
def watch():
    while True:
        try:
            st=g("/api/status")
            if st.get("phase") and (not seen or seen[-1]!=st["phase"]): seen.append(st["phase"])
            if not st.get("busy") and st.get("attached"): break
        except Exception: pass
        time.sleep(0.4)
th=threading.Thread(target=watch, daemon=True); th.start()
t0=time.time()
a=json.loads(urllib.request.urlopen(urllib.request.Request(B+"/api/attach", method="POST"), timeout=900).read())
print("\nvia server: %.1fs ok=%s" % (time.time()-t0, a.get("ok")))
th.join(3)
print("phases the UI would have shown:", " -> ".join(seen))
m=g("/api/managers"); an=g("/api/manager?team="+m["rose"]["team"])
print("\n%s  XI %s  formation %s match=%s  depth %d/%d  buys %d loans %d sells %d"
      % (an["club"], an["xi_avg"], an["formation"].get("memory_shape"),
         an["formation"].get("match"), an["depth"]["covered"], an["depth"]["slots"],
         len(an["buys"]), len(an["loans"]), len(an["sells"])))
srv.shutdown()
