import sys, statistics
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, server
r = server.ROSE; r.attach()
rows = r.scored()
w = [x["per_1k"] for x in rows if x["per_1k"] and x["ca"] >= 120]
print("players %d | with wage %d | median ability per 1k wage (CA>=120): %.1f"
      % (len(rows), sum(1 for x in rows if x["wage"]), statistics.median(w)))
exp = [x for x in rows if x["years_left"] is not None and x["years_left"] <= 1]
print("contracts expiring within a year: %d" % len(exp))
for a in server.advice():
    if a["kind"] in ("expiring",):
        print("\n[%s] %s\n   %s" % (a["kind"].upper(), a["title"], a["body"]))
print("\n--- Alex Mills through the full stack ---")
p = next(x for x in r.players if x.uid == 2002131583)
print(p, "wage", p.wage, "expiry", p.contract_expiry)
