import sys, json, threading, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8812), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8812"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=900).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=900).read())
a=po("/api/attach"); print("attach:", {k:v for k,v in a.items() if k!="error"})
m=g("/api/managers"); print("rose:", m["rose"])
an=g("/api/manager?team="+m["rose"]["team"])
f=an["formation"]
print("\nFORMATION FROM MEMORY: read=%s shape=%s config=%s match=%s saved=%d\n  %s"
      % (f.get("read"), f.get("memory_shape"), f.get("config_shape"), f.get("match"),
         f.get("saved",0), f.get("note")))
print("\n%s  squad %d  XI avg %s  %s/%d in the division"
      % (an["club"], an["squad_size"], an["xi_avg"], an["position"], len(an["table"])))
d=an["depth"]; print("depth: %d/%d filled, %d covered, uncovered=%s" % (d["filled"],d["slots"],d["covered"],d["uncovered"]))
print("\nDEPTH CHART")
for s in an["shape"]:
    print("  %-4s %-4s/%-3s  1. %-24s %3s   2. %-24s %3s %s"
          % (s["slot"], s["in_poss"], s["out_poss"], (s["name"] or "-")[:24], s["ca"],
             (s["backup"] or "NOBODY")[:24], s["backup_ca"] or "-",
             "(mem)" if s.get("from_memory") else ""))
print("\nSELL (%d)" % len(an["sells"]))
for x in an["sells"]:
    print("  %-24s CA%3d PA%3d age%3d proj%6.1f  behind %-20s (%d)  wage %s"
          % (x["name"][:24], x["ca"], x["pa"], x["age"], x["projected"],
             str(x["blocked_by"])[:20], x["bar"], x["wage"]))
print("\nLOAN (%d)" % len(an["loans"]))
for x in an["loans"]:
    print("  %-24s CA%3d PA%3d age%3d proj%6.1f  behind %-20s (%d)"
          % (x["name"][:24], x["ca"], x["pa"], x["age"], x["projected"],
             str(x["blocked_by"])[:20], x["bar"]))
print("\nKEEP AS COVER (%d): %s" % (len(an["cover"]), ", ".join(x["name"] for x in an["cover"][:12])))
print("\nINSTRUCTIONS")
for i in an["instructions"]:
    print("  [%-8s] %s" % (i["kind"], i["title"]))
html = urllib.request.urlopen(B+"/", timeout=60).read()
print("\npage %d bytes  pitch=%s prov=%s clearout=%s" % (len(html), b"drawPitch" in html, b"#prov" in html, b"clear-out" in html))
srv.shutdown()
