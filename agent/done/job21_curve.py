import sys
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, server
r = server.ROSE; r.attach()
print("curve tail (CA bucket -> median reputation):")
for k in sorted(r.rep_curve)[-12:]:
    print("   CA %3d : %8.0f" % (k, r.rep_curve[k]))
print("\ninverse spot-checks (reputation -> ability the game prices him at):")
for rep in (500, 2000, 4000, 6000, 7500, 8600, 9200, 9400, 9800):
    print("   rep %6d -> CA %6.1f" % (rep, r.expected_ca(rep)))
rows = r.scored()
print("\nsanity: the very best players should have surplus near zero, not huge")
for x in sorted(rows, key=lambda z:-z["ca"])[:6]:
    print("   uid %-12d CA %3d age %2d rep %6d priced-as %6.1f surplus_now %6.1f"
          % (x["uid"],x["ca"],x["age"],x["rep"],x["market_ca"],x["surplus_now"]))
print("\n--- ADVICE ---")
for a in server.advice():
    if a["kind"] in ("sign now","invest"):
        print("[%s] %s\n   %s\n" % (a["kind"].upper(), a["title"], a["body"]))
