"""Job 18 - diagnose the scoring. Is there a real reputation residual to exploit?"""
import sys, statistics
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, server
r = server.ROSE; r.attach()
rows = r.scored()
print("players scored:", len(rows))

for lo in (100, 130, 150, 165):
    sub = [x for x in rows if x["ca"] >= lo]
    res = [x["rep_expected"] - x["rep"] for x in sub]
    res.sort()
    if not res: continue
    n=len(res)
    print("\nCA >= %d  (n=%d)  residual = expected_rep - actual_rep" % (lo, n))
    print("   p10 %7d  p25 %7d  median %7d  p75 %7d  p90 %7d  max %7d"
          % (res[n//10], res[n//4], res[n//2], res[3*n//4], res[9*n//10], res[-1]))
    sd = statistics.pstdev(res) or 1
    print("   stdev %7.0f   players >1sd below market: %d   >2sd: %d"
          % (sd, sum(1 for v in res if v > sd), sum(1 for v in res if v > 2*sd)))

print("\n=== biggest residuals at CA>=150 (genuinely unknown good players) ===")
sub = sorted([x for x in rows if x["ca"] >= 150], key=lambda x: -(x["rep_expected"]-x["rep"]))[:12]
for x in sub:
    print("  uid %-12d CA %3d PA %3d age %2d %-7s rep %6d exp %6d  gap %6d  %s %.1f"
          % (x["uid"],x["ca"],x["pa"],x["age"],x["pos"],x["rep"],x["rep_expected"],
             x["rep_expected"]-x["rep"], x["role"], x["role_score"]))

print("\n=== age profile of CA>=150 ===")
import collections
c = collections.Counter(x["age"] for x in rows if x["ca"]>=150)
for a in sorted(c): print("   age %2d : %5d" % (a, c[a]))

print("\n=== how many strong young players with real headroom? ===")
for minca, minroom, maxage in ((120,20,21),(130,15,23),(140,10,24),(150,5,26)):
    n = sum(1 for x in rows if x["ca"]>=minca and x["headroom"]>=minroom and x["age"]<=maxage)
    print("   CA>=%d, headroom>=%d, age<=%d : %d players" % (minca,minroom,maxage,n))
