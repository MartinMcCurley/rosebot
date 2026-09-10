import sys, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8805), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8805"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=400).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=400).read())
po("/api/attach")
st=g("/api/status")
print("game date from API:", st["game_date"], "(expected 2032-05-19)")
c=g("/api/clubs"); print("clubs listed:", c["count"])
mun=[x for x in c["clubs"] if x["club"]=="MUN"]
print("MUN entries:", mun)
a=g("/api/manager?team="+mun[0]["team"])
print("\n%s  XI avg %.1f  position %s/%d  wage bill %s" % (a["club"],a["xi_avg"],a["position"],len(a["table"]),f"{a['wage_bill']:,}"))
print("\nweakest slots:")
for s in sorted(a["slots"], key=lambda s:s["gap"])[:3]:
    print("   %-4s %-24s CA %3d  median %5.1f  gap %+.0f" % (s["slot"], s["player"], s["ca"], s["league_median"], s["gap"]))
print("\ninstructions: %d" % len(a["instructions"]))
for i in a["instructions"]:
    print("   [%s] %s" % (i["kind"], i["title"]))
srv.shutdown()
