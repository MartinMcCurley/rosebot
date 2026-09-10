import sys, time, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8819), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8819"
g=lambda p:(lambda t0: (lambda d: (time.time()-t0, d))(json.loads(urllib.request.urlopen(B+p,timeout=900).read())))(time.time())
t0=time.time()
a=json.loads(urllib.request.urlopen(urllib.request.Request(B+"/api/attach",method="POST"),timeout=900).read())
print("attach          %.1fs  ok=%s players=%s" % (time.time()-t0, a.get("ok"), a.get("players")))
dt,m=g("/api/managers"); print("managers        %.1fs  rose -> %s" % (dt, m["rose"]["club"]))
dt,an=g("/api/manager?team="+m["rose"]["team"]); print("manager (1st)   %.1fs" % dt)
dt,an2=g("/api/manager?team="+m["rose"]["team"]); print("manager (again) %.1fs  <- cached tactic scan" % dt)
print("\n%s  XI %s  formation %s match=%s  depth %d/%d covered  uncovered=%s"
      % (an["club"], an["xi_avg"], an["formation"].get("memory_shape"),
         an["formation"].get("match"), an["depth"]["covered"], an["depth"]["slots"],
         an["depth"]["uncovered"]))
print("instructions:", ", ".join("%s" % i["kind"] for i in an["instructions"]))
for ep in ("/api/status","/api/advice","/api/density","/api/players","/api/clubs"):
    try: dt,_=g(ep); print("  %-20s %.1fs ok" % (ep, dt))
    except Exception as e: print("  %-20s FAILED %s" % (ep, e))
html=urllib.request.urlopen(B+"/",timeout=60).read()
print("page %d bytes" % len(html))
srv.shutdown()
