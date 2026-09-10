import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager, datetime as dt
r = server.ROSE; r.attach()
print("game date derived:", r.game_date, "(expected 2032-05-19)")
for uid, exp in ((2002131583,21),(2002133839,21),(2002181264,20),(2000269944,20),(2000391880,21)):
    p = next(x for x in r.players if x.uid==uid)
    t = r.today()
    age = t.year-p.dob.year-((t.month,t.day)<(p.dob.month,p.dob.day))
    print("   %-20s age %2d (FM %d) %s" % (p.name, age, exp, "OK" if age==exp else "MISMATCH"))
best={}
for p in r.players:
    if p.club=="MUN" and p.team_addr: best[p.team_addr]=best.get(p.team_addr,0)+1
mun=max(best,key=best.get)
a=manager.analyse(r,mun)
print("\nMUN XI avg %.1f, position %s of %d" % (a["xi_avg"],a["position"],len(a["table"])))
for i in manager.instructions(a):
    print("\n[%s] %s\n   %s" % (i["kind"].upper(), i["title"], i["body"]))
