import sys, json, threading, urllib.request, textwrap
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(("127.0.0.1", 8823), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B="http://127.0.0.1:8823"
g=lambda p: json.loads(urllib.request.urlopen(B+p, timeout=900).read())
po=lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(B+p, method="POST"), timeout=900).read())
po("/api/attach")
m=g("/api/managers"); an=g("/api/manager?team="+m["rose"]["team"])
print("%s  XI %s  reference fee %s" % (an["club"], an["xi_avg"], an["reference_fee"]))

print("\n=== LOAN (%d)  [22 and under, >=20%% still to reach]" % len(an["loans"]))
for x in an["loans"]:
    print("  %-24s age%3d CA%4d PA%4d  still to come %5.1f%%  ceiling clears bar: %s"
          % (x["name"][:24], x["age"], x["ca"], x["pa"], x["unrealised"], x["ceiling_clears_bar"]))
print("\n=== SELL (%d)" % len(an["sells"]))
for x in an["sells"]:
    print("  %-24s age%3d CA%4d PA%4d  still to come %5.1f%%  behind %s"
          % (x["name"][:24], x["age"], x["ca"], x["pa"], x["unrealised"], x["blocked_by"]))
print("\n=== KEPT (%d): %s" % (len(an["cover"]), ", ".join("%s(%s)" % (c["name"], c["verdict"]) for c in an["cover"][:10])))

print("\n=== BARGAINS - best value in the game for this shape")
print("  %-4s %-24s %-8s %3s %4s %4s %6s %6s %10s %8s" % ("slot","player","club","age","CA","PA","left%","grows","bid","per £1M"))
for b in an["bargains"]:
    print("  %-4s %-24s %-8s %3d %4d %4d %5.0f%% %6.0f %10s %8s"
          % (b["slot"], b["name"][:24], (b["club"] or "-")[:8], b["age"], b["ca"], b["pa"],
             b["unrealised"], b["projected"],
             ("%.1fM" % (b["bid"]/1e6)) if b["bid"] else "free",
             ("%.1f" % b["per_million"]) if b["per_million"] else "inf"))

print("\n=== SLOT TARGETS")
for s in an["buys"]:
    if not s["targets"]: continue
    t=s["targets"][0]
    print("  %-4s (%s) -> %-22s age%3d CA%4d PA%4d grows to %5.1f  bid %8s  per£1M %5s  ready=%s"
          % (s["slot"], s["need"], t["name"][:22], t["age"], t["ca"], t["pa"], t["projected"],
             ("%.1fM" % (t["bid"]/1e6)) if t["bid"] else "free",
             ("%.1f" % t["per_million"]) if t.get("per_million") else "inf", t.get("ready")))

print("\n=== CARDS")
for i in an["instructions"]:
    print("-" * 76)
    print("[%s] %s" % (i["kind"].upper(), i["title"]))
    print(textwrap.fill(i["body"], 74, initial_indent="  ", subsequent_indent="  "))
    if i.get("metrics"): print("  " + " | ".join("%s %s" % kv for kv in i["metrics"].items()))
srv.shutdown()
