"""Job 65 - find sale value / asking price, the number a club will actually accept.

Genie Scout shows both for our two reference players:
  Mills  value 32,566,530  sale value 88,199,980
  Smit   value 23,992,000  sale value 60,785,460
Value turned out to be +564. Search with TOLERANCE this time, not exact match -
that is what hid the value field for so long.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF, CONTRACT_PTR = 0x4509828, 968, 660, 816
GROUND = {
    2002131583: ("Alex Mills", 32_566_530, 88_199_980),
    2002133839: ("Wouter Smit", 23_992_000, 60_785_460),
}
TOL = 0.01

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    data = {}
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
                uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
                if uid in GROUND:
                    cp = int.from_bytes(rec[CONTRACT_PTR:CONTRACT_PTR + 8], "little")
                    con = p.read_safe(cp, 200) if 0x10000000000 < cp < 0x7FF000000000 else b""
                    ptrs = {}
                    for o in range(0, PSTRIDE - 7, 8):
                        v = int.from_bytes(rec[o:o + 8], "little")
                        if 0x10000000000 < v < 0x7FF000000000:
                            b = p.read(v, 640)
                            if b:
                                ptrs[o] = b
                    data[uid] = (rec, con, ptrs)
            off += n
    print("records: %d\n" % len(data))

    def near(v, t):
        return t and abs(v - t) <= t * TOL

    for target_idx, label in ((2, "SALE VALUE"), (1, "VALUE (control)")):
        print("=== offsets matching %s for BOTH players (within 1%%) ===" % label)
        found = False
        # player record
        for o in range(0, PSTRIDE - 3, 4):
            ok = True
            vals = []
            for uid, g in GROUND.items():
                rec = data[uid][0]
                v = int.from_bytes(rec[o:o + 4], "little")
                vals.append(v)
                if not near(v, g[target_idx]):
                    ok = False
                    break
            if ok:
                found = True
                print("   player +%-4d  %s" % (o, [f"{v:,}" for v in vals]))
        # contract
        for o in range(0, 196, 4):
            ok, vals = True, []
            for uid, g in GROUND.items():
                con = data[uid][1]
                if len(con) < o + 4:
                    ok = False; break
                v = int.from_bytes(con[o:o + 4], "little")
                vals.append(v)
                if not near(v, g[target_idx]):
                    ok = False; break
            if ok:
                found = True
                print("   contract +%-4d  %s" % (o, [f"{v:,}" for v in vals]))
        # one level out - only offsets present for both players
        common = set(data[2002131583][2]) & set(data[2002133839][2])
        for po in sorted(common):
            blobs = [data[uid][2][po] for uid in GROUND]
            for o in range(0, min(len(b) for b in blobs) - 3, 4):
                vals = [int.from_bytes(b[o:o + 4], "little") for b in blobs]
                if all(near(v, GROUND[uid][target_idx])
                       for v, uid in zip(vals, GROUND)):
                    found = True
                    print("   rec+%d -> +%-4d  %s" % (po, o, [f"{v:,}" for v in vals]))
        if not found:
            print("   none")
        print()
