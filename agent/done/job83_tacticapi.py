"""Job 83 - does tactic.py read Celtic's formation out of memory?"""
import sys, json
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, tactic, manager

r = engine.Rose()
print("attach:", r.attach(), r.error)
mg = manager.managers(r)
for m in mg: print("   %-22s -> %s  team=%s" % (m["name"], m["club"], m["team"]))
rose = next((m for m in mg if "rose" in m["name"].lower()), None)
print("rose:", rose)
team = int(rose["team"], 16)

tacs = tactic.for_team(r, team)
print("\n%d tactics saved by %s" % (len(tacs), rose["club"]))
for t in tacs:
    print("  #%d @%s  %d slots  keepers=%d  shape=%s  strikerless=%s"
          % (t["index"], t["addr"], t["count"], t["keepers"], t["name"], t["strikerless"]))
if tacs:
    t = tacs[0]
    print("\nactive candidate: %s" % t["name"])
    for s in sorted(t["slots"], key=lambda s: (s["line_index"], s["col_index"])):
        print("   line %2d col %d   x=%5.1f y=%5.1f   colmask=0x%04x linemask=0x%04x  a=%d b=%d c=%d d=%d"
              % (s["line_index"], s["col_index"], s["x"], s["y"], s["col"], s["line"],
                 s["a"], s["b"], s["c"], s["d"]))
    pairs = tactic.match_shape(t, manager.SHAPE)
    print("\nmatched onto the configured shape:")
    if pairs:
        for p in pairs:
            print("   %-4s x=%5.1f y=%5.1f  b=%d d=%d" % (p["slot"], p["x"], p["y"], p["b"], p["d"]))
    else:
        print("   no match (line sizes differ)")
