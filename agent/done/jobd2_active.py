"""Job d2 - which of the saved tactics is the one actually being used.

Arsenal has eight TACTICS_CREATOR entries and two of them are full elevens,
both decoding to 3-4-3. `verify()` currently takes the first, which is a coin
flip. Three things would settle it, cheapest first:

  1. A POINTER. If db::TEAM, or the array itself, holds a pointer equal to one
     of the creator addresses, that is the selected tactic and the job is done.
     Test it directly rather than guessing offsets.
  2. AN INDEX. Failing that, look for a small integer 0..7 anywhere in the
     array or the team that would index the creator vector.
  3. A NAME. Saved tactics are named in the UI. If a creator holds a name
     pointer, Rose Bot can say "using <name>" instead of guessing, which is
     worth more than either of the above.

Also dumps enough of a creator to see whether the 48-byte slot really is the
whole slot, since the role and duty bytes have never been found.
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

PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000

rose = engine.Rose()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
print("attached: %d players, %s" % (len(rose.players), rose.game_date))

mine = None
for m in manager.managers(rose):
    if m["name"] == "Rose Bot" and m.get("team"):
        mine = int(m["team"], 16)
        club = m["club"]
if mine is None:
    raise SystemExit("Rose Bot's club not found")
print("Rose Bot runs %s, team 0x%x" % (club, mine))

arrays = tactic.read_arrays(rose)
ents = arrays.get(mine) or []
if not ents:
    raise SystemExit("no tactics array for that team")
ent = ents[0]
creators = ent["creators"]
cset = set(creators)
print("array 0x%x, %d creators" % (ent["addr"], len(creators)))
for i, c in enumerate(creators):
    slots = tactic.read_creator(rose, c)
    lay = tactic.layout(slots)
    print("  [%d] 0x%x  %2d slots  %s" % (i, c, len(slots), (lay or {}).get("name")))


def name_at(addr):
    return fm26.read_name(lambda a, n: rose.read_at(a, n), addr)


def probe(label, base, span):
    """Every pointer in this object: does it hit a creator, and is it a string?"""
    blob = rose.read_at(base, span)
    print("\n=== %s 0x%x, %d bytes ===" % (label, base, len(blob)))
    print(mk.hexdump(blob[:min(len(blob), 256)], base))
    for off in range(0, len(blob) - 8, 8):
        v = int.from_bytes(blob[off:off + 8], "little")
        if v in cset:
            print("  >>> +%-4d POINTS AT CREATOR [%d]" % (off, creators.index(v)))
        elif PTR_LO < v < PTR_HI:
            nm = name_at(base + off)
            if nm and nm.isprintable() and len(nm) >= 2:
                print("  +%-4d -> string %r" % (off, nm))
    # small integers that could index the vector
    for off in range(0, len(blob) - 4, 4):
        v = int.from_bytes(blob[off:off + 4], "little")
        if 0 < v < len(creators):
            print("  +%-4d u32 = %d  (a valid creator index)" % (off, v))


probe("TACTICS_CREATOR_ARRAY", ent["addr"], 0x100)
probe("db::TEAM", mine, fm26.TEAM_SIZE)

club_ptr = rose.u64(mine + fm26.OFF_T_CLUB)
if PTR_LO < club_ptr < PTR_HI:
    probe("db::CLUB", club_ptr, fm26.CLUB_SIZE)

for i, c in enumerate(creators[:3]):
    probe("creator[%d]" % i, c, 0x80)

print("\n=== a full slot, 0x40 bytes, from creator 0 ===")
slots = tactic.read_creator(rose, creators[0])
for s in slots[:3]:
    d = rose.read_at(s["addr"], 0x40)
    print(mk.hexdump(d, s["addr"]))
    print()

print("\n=== does anything in the whole heap point at a creator? ===")
# The selected tactic almost certainly has a pointer to it from somewhere.
hits = rose.scan(creators[0].to_bytes(8, "little"))
print("creator[0] 0x%x is pointed at from %d places" % (creators[0], len(hits)))
for h in hits[:12]:
    print("   0x%x" % h)
print("done")
