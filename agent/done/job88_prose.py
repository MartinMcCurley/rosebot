import sys, json, threading, urllib.request, textwrap
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8815), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8815"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=900).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=900).read())
po("/api/attach")
m=g("/api/managers"); an=g("/api/manager?team="+m["rose"]["team"])
for i in an["instructions"]:
    print("=" * 78)
    print("[%s] %s" % (i["kind"].upper(), i["title"]))
    print(textwrap.fill(i["body"], 76, initial_indent="  ", subsequent_indent="  "))
    if i.get("metrics"): print("  " + " | ".join("%s %s" % kv for kv in i["metrics"].items()))
srv.shutdown()
