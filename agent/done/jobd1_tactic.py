"""Job d1 - human managers, and enough tactic data to derive the shape.

Two things this session needs.

1. WHO ELSE IS HUMAN. Rose Bot is Arsenal now, with humans at Rangers and
   Celtic. A human-managed club does not sell to you on the AI's terms, so
   every player at one has to come out of the target lists.

2. THE GRID SEMANTICS. manager.SHAPE is still hardcoded to Celtic's
   strikerless 3-4-3, which is wrong for Arsenal and will be wrong again next
   save. The fix is to derive the shape from memory instead of configuring it,
   and for that the column and line masks have to mean something absolute -
   an actual pitch stratum and an actual channel - rather than just an
   ordering. This dumps the raw masks for the human clubs and for a spread of
   AI clubs so the mapping can be worked out from real formations.

3. WHICH TACTIC IS ACTIVE. `verify()` currently takes the first eleven-player
   tactic it finds, which is a guess. Dump the bytes around the array and each
   creator looking for a selected index.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "ui"))
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "src", "rose_scanner"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import engine      # noqa: E402
import fm26        # noqa: E402
import manager     # noqa: E402
import tactic      # noqa: E402
import memkit as mk  # noqa: E402

rose = engine.Rose()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
print("attached: %d players, game date %s" % (len(rose.players), rose.game_date))

print("\n=== human managers ===")
humans = manager.managers(rose)
for m in humans:
    print("  %-28s -> %-10s team %s" % (m["name"], m["club"], m["team"]))

by_club = {}
for p in rose.players:
    if p.team_addr and p.club:
        by_club.setdefault(p.club, p.team_addr)

print("\n=== tactics, raw masks ===")
want = [m["club"] for m in humans if m["club"]]
for extra in ("MCI", "LIV", "CHE", "RM", "FCB", "Celtic", "RAN", "ARS"):
    if extra in by_club and extra not in want:
        want.append(extra)

arrays = tactic.read_arrays(rose)
print("clubs with a tactics array: %d" % len(arrays))

seen = 0
for club in want:
    team = by_club.get(club)
    if not team:
        print("\n%s: no team address" % club)
        continue
    ents = arrays.get(team) or []
    if not ents:
        print("\n%s (team 0x%x): no tactics array" % (club, team))
        continue
    print("\n--- %s (team 0x%x), %d array(s) ---" % (club, team, len(ents)))
    for ent in ents:
        a = ent["addr"]
        head = rose.read_at(a, 0x80)
        print("  ARRAY 0x%x, %d creators" % (a, len(ent["creators"])))
        print(mk.hexdump(head, a))
        for i, c in enumerate(ent["creators"]):
            slots = tactic.read_creator(rose, c)
            lay = tactic.layout(slots)
            print("    creator %d @0x%x  slots %d  shape %s"
                  % (i, c, len(slots), (lay or {}).get("name")))
            chead = rose.read_at(c, 0x40)
            print("      creator head: %s" % chead[:0x30].hex())
            for s in sorted(slots, key=lambda s: (s["line"], s["col"])):
                print("        col 0x%04x (bit %2d)  line 0x%04x (bit %2d)  "
                      "a=%d b=%d c=%d d=%d"
                      % (s["col"], s["col"].bit_length() - 1,
                         s["line"], s["line"].bit_length() - 1,
                         s["a"], s["b"], s["c"], s["d"]))
        seen += 1
    if seen >= 6:
        break

print("\n=== every distinct line mask seen across all clubs ===")
import collections
lines = collections.Counter()
cols = collections.Counter()
combos = collections.Counter()
for team, ents in arrays.items():
    for ent in ents:
        for c in ent["creators"]:
            for s in tactic.read_creator(rose, c):
                lines[s["line"]] += 1
                cols[s["col"]] += 1
                combos[(s["line"], s["col"])] += 1
for m, n in sorted(lines.items()):
    print("  line 0x%04x  bit %2d  seen %d" % (m, m.bit_length() - 1, n))
print("  --- columns ---")
for m, n in sorted(cols.items()):
    print("  col  0x%04x  bit %2d  seen %d" % (m, m.bit_length() - 1, n))
print("  --- how many distinct (line,col) cells exist: %d" % len(combos))
print("\ndone")
