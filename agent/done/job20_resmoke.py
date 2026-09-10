"""Job 17 - smoke-test the Rose-bot engine end to end."""
import sys, time, json
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, server

t0=time.time()
ok = engine.find_fm()
print("find_fm ->", ok)
r = server.ROSE
print("attaching...")
good = r.attach()
print("attach ok=%s err=%s players=%d in %.1fs" % (good, r.error, len(r.players), time.time()-t0))
if not good: raise SystemExit(1)
print("module base 0x%x  pid %s" % (r.module_base, r.pid))
print("market curve (CA bucket -> median reputation):")
for k in sorted(r.rep_curve)[::4]:
    print("   CA %3d : %8.0f" % (k, r.rep_curve[k]))
t=time.time(); rows = r.scored(); print("\nscored %d players in %.1fs" % (len(rows), time.time()-t))
print("\n--- ADVICE FEED ---")
for a in server.advice():
    print("\n[%s] %s" % (a["kind"].upper(), a["title"]))
    print("   " + a["body"])
    if a.get("metrics"): print("   " + json.dumps(a["metrics"]))
print("\n--- top 10 by rose score ---")
for x in sorted(rows,key=lambda z:-z["rose"])[:10]:
    print("  uid %-12d CA %3d PA %3d age %2d %-8s rep %6d (exp %6d) role %-18s %.1f  rose %.1f"
          % (x["uid"],x["ca"],x["pa"],x["age"],x["pos"],x["rep"],x["rep_expected"],x["role"],x["role_score"],x["rose"]))
d = server.density()
print("\ndensity: %d bins, max %d, curve %d pts" % (len(d["bins"]), d["max"], len(d["curve"])))
