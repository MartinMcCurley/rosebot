import sys, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8810), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8810"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=600).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=600).read())
a=po("/api/attach"); print("attach:", {k:v for k,v in a.items() if k!="error"})
st=g("/api/status"); print("game date:", st["game_date"])
m=g("/api/managers")
print("\nmanagers:")
for x in m["managers"]: print("   %-22s -> %s" % (x["name"], x["club"]))
print("rose:", m["rose"])
an=g("/api/manager?team="+m["rose"]["team"])
print("\n%s  squad %d  shape avg CA %s  position %s/%d"
      % (an["club"], an["squad_size"], an["shape_avg"], an["position"], len(an["table"])))
print("\nshape:")
for s in an["shape"]:
    print("   %-4s %-4s/%-3s  %-26s CA %3s  x/y ip %2d,%2d  op %2d,%2d"
          % (s["slot"], s["in_poss"], s["out_poss"], (s["name"] or "-")[:26], s["ca"],
             s["x_ip"], s["y_ip"], s["x_op"], s["y_op"]))
print("\ninstructions:")
for i in an["instructions"]: print("   [%s] %s" % (i["kind"], i["title"]))
html = urllib.request.urlopen(B+"/", timeout=60).read()
print("\npage %d bytes, has pitch: %s" % (len(html), b"drawPitch" in html))
srv.shutdown()
