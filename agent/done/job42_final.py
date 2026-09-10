"""Job 22 - start the real server and exercise every endpoint."""
import sys, threading, time, json, urllib.request
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer

srv = ThreadingHTTPServer(("127.0.0.1", 8799), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8799"
def get(p):
    with urllib.request.urlopen(B+p, timeout=300) as r: return r.read()
def post(p):
    req = urllib.request.Request(B+p, method="POST")
    with urllib.request.urlopen(req, timeout=300) as r: return json.loads(r.read())

html = get("/")
print("GET /            -> %d bytes, has <title>Rose-bot: %s" % (len(html), b"<title>Rose-bot" in html))
print("POST /api/attach -> ", end="", flush=True)
t=time.time(); a = post("/api/attach")
print("ok=%s players=%s in %.1fs" % (a["ok"], a.get("players"), time.time()-t))
for path in ("/api/status", "/api/advice", "/api/density",
             "/api/players?sort=surplus&limit=5",
             "/api/players?pos=GK&maxage=24&minca=150&limit=3",
             "/api/player/2002131583"):
    d = json.loads(get(path))
    n = len(d) if isinstance(d, list) else (len(d.get("rows", [])) if "rows" in d else "obj")
    print("GET %-44s -> ok (%s)" % (path, n))
d = json.loads(get("/api/player/2002131583"))
print("\nAlex Mills through the API: CA %d PA %d age %s  Acc %d (raw %d)  Pace %d (raw %d)"
      % (d["ca"], d["pa"], d["age"], d["attributes"]["Acceleration"], d["raw"]["Acceleration"],
         d["attributes"]["Pace"], d["raw"]["Pace"]))
print("best role: %s %.1f" % (d["role"], d["role_score"]))
dd = json.loads(get("/api/density"))
print("chart data: %d bins, %d curve points" % (len(dd["bins"]), len(dd["curve"])))
rows = json.loads(get("/api/players?pos=GK&maxage=24&minca=150&limit=3"))["rows"]
print("\nfiltered example - keepers, U24, CA 150+:")
for r in rows:
    print("   uid %-12d CA %3d age %2d %-18s %.1f  surplus %.1f" % (r["uid"],r["ca"],r["age"],r["role"],r["role_score"],r["surplus"]))
srv.shutdown()
print("\nALL ENDPOINTS OK")
