"""Job 57 - which player-record offset holds the current game date?

2032-05-19 packed = (2032<<16)|140 = 133169292, and it occurs ~126,870 times,
about once per player. Find the offset and we can read the clock off any record.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import collections, datetime as dt
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF = 0x4509828, 968, 660
TODAY = (2032 << 16) | 140
KNOWN = {2002131583: ("Alex Mills", dt.date(2010, 12, 12), 21),
         2002133839: ("Wouter Smit", dt.date(2010, 10, 21), 21),
         2002181264: ("Txomin Martinez", dt.date(2012, 4, 9), 20),
         2000269944: ("Flavio Ferreira", dt.date(2012, 4, 16), 20),
         2000391880: ("Gary Robinson", dt.date(2011, 4, 9), 21)}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    needle = None
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    tb = TODAY.to_bytes(4, "little")
    offs = collections.Counter()
    n_rec = 0
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                a = r["base"] + off + i
                rec = p.read_safe(a, PSTRIDE)
                n_rec += 1
                j = rec.find(tb)
                while j != -1:
                    offs[j] += 1
                    j = rec.find(tb, j + 1)
            off += n
    print("records scanned: %d" % n_rec)
    print("\noffsets holding 2032-05-19:")
    for o, c in offs.most_common(8):
        print("   +%-4d in %6d/%d records (%.1f%%)" % (o, c, n_rec, 100.0 * c / n_rec))

    print("\n=== verifying ages against 19 May 2032 ===")
    today = dt.date(2032, 5, 19)
    for uid, (nm, dob, expect) in KNOWN.items():
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        print("   %-18s born %s -> age %2d  (FM shows %d)  %s"
              % (nm, dob, age, expect, "MATCH" if age == expect else "NO"))
