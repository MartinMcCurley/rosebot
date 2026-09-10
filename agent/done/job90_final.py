import sys, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8817), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8817"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=900).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=900).read())
a=po("/api/attach"); print("attach:", a.get("ok"), a.get("players"), "players")
m=g("/api/managers")
print("auto-detected:", m["rose"]["name"], "->", m["rose"]["club"])
an=g("/api/manager?team="+m["rose"]["team"])
f=an["formation"]
print("formation: read=%s memory=%s config=%s match=%s (%d tactics saved)"
      % (f["read"], f.get("memory_shape"), f.get("config_shape"), f.get("match"), f.get("saved")))
print("depth: %d/%d covered, uncovered=%s" % (an["depth"]["covered"], an["depth"]["slots"], an["depth"]["uncovered"]))
print("moves: %d buy/depth, %d loan, %d sell, %d kept as cover"
      % (sum(1 for i in an["instructions"] if i["kind"] in ("buy","depth")),
         len(an["loans"]), len(an["sells"]), len(an["cover"])))
names=[t["targets"][0]["name"] for t in an["buys"] if t.get("targets")]
print("targets unique:", len(names)==len(set(names)), names)
# every other endpoint still alive
for ep in ("/api/status","/api/advice","/api/density","/api/players?maxage=99","/api/clubs"):
    try: d=g(ep); print("  %-28s ok" % ep)
    except Exception as e: print("  %-28s FAILED %s" % (ep, e))
html = urllib.request.urlopen(B+"/", timeout=60).read()
print("page %d bytes" % len(html))
srv.shutdown()
