"""Serve the NEW code on 8831 for a couple of minutes so the UI can be checked
without disturbing the server Martin has open."""
import sys, time, threading, json, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8831), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
print("serving on 8831")
a = json.loads(urllib.request.urlopen(urllib.request.Request(
    "http://127.0.0.1:8831/api/attach", method="POST"), timeout=600).read())
print("attached:", a.get("ok"), a.get("players"), flush=True)
for i in range(15):
    time.sleep(10)
    print("  alive %ds" % ((i + 1) * 10), flush=True)
srv.shutdown()
print("done")
