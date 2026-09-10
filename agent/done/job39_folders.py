import sys, json, threading, time, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8801), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8801"
def get(p):
    with urllib.request.urlopen(B+p, timeout=300) as r: return json.loads(r.read())
def post(p):
    with urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=300) as r:
        return json.loads(r.read())
print("names dir:", server.os.path.abspath(server.NAMES_DIR))
print("reload ->", post("/api/names/reload"))
print("attach ->", {k:v for k,v in post("/api/attach").items() if k!="error"})
st=get("/api/status"); print("names known:", st["names_known"])
d=get("/api/players?limit=4&sort=surplus")
for r in d["rows"]: print("   ", r.get("name"), "| uid", r["uid"], "CA", r["ca"], "wage", r["wage"])
print("\nsearch 'Mills' ->", [(r.get('name'), r['uid']) for r in get("/api/players?uid=Mills&limit=5")["rows"]])
print("player API name:", get("/api/player/2002131583").get("name"))
for a in get("/api/advice")[:3]: print("\n[%s] %s" % (a["kind"], a["title"]))
srv.shutdown(); print("\nOK")
