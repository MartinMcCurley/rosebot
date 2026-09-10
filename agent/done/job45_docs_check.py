import sys, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8802), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8802"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=300).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=300).read())
print("attach:", {k:v for k,v in po("/api/attach").items() if k!="error"})
for term in ("Haaland","Saka","Vinic","Mills","Bellingham"):
    r=g("/api/players?uid=%s&limit=3"%term)["rows"]
    print("  search %-12s -> %s" % (term, [(x["name"], x["ca"], x["wage"]) for x in r]))
d=g("/api/player/19302146")
print("\nVinicius: name=%r full=%r common=%r CA=%s wage=%s" % (d["name"],d["full_name"],d["common_name"],d["ca"],d["wage"]))
print("\nadvice headlines:")
for a in g("/api/advice")[1:6]: print("   [%s] %s" % (a["kind"], a["title"]))
srv.shutdown()
