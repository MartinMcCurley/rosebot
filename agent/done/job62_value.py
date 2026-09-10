"""Job 62 - value is a RANGE, so look for pairs, not a single figure.

The earlier "value is not stored" conclusion searched for 32,566,530 - Genie
Scout's own single computed figure. FM shows a range, so that number would never
appear even if both endpoints are stored. Test three players whose ranges we
know, straight from their own records rather than sweeping memory.

  Elyh Harrison  2000190299  550,000 - 900,000       32K p/w
  Festy Ebosele    29216094  16,500,000 - 19,500,000 50K p/w
  Kai Rooney     2002042589  2,500,000 - 3,700,000   13K p/w
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import os
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF, CONTRACT_PTR = 0x4509828, 968, 660, 816
WANT = {
    2000190299: ("Elyh Harrison", 550_000, 900_000, 32_000),
    29216094:   ("Festy Ebosele", 16_500_000, 19_500_000, 50_000),
    2002042589: ("Kai Rooney", 2_500_000, 3_700_000, 13_000),
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    recs = {}
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                a = r["base"] + off + i
                u = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
                if u in WANT:
                    recs[u] = a
            off += n
    print("found %d/%d records\n" % (len(recs), len(WANT)))

    def scan(blob, base_label, lo, hi, wage):
        """Report u32s that look like money, flagging the ones we expect."""
        out = []
        for o in range(0, len(blob) - 3):
            v = int.from_bytes(blob[o:o + 4], "little")
            if v < 1000 or v > 500_000_000:
                continue
            tag = ""
            for name, target in (("LOW", lo), ("HIGH", hi), ("WAGE", wage)):
                if target and abs(v - target) <= max(2, target * 0.03):
                    tag = "  <<< %s (shown %s)" % (name, f"{target:,}")
            if tag:
                out.append("   %s +%-4d u32 = %-14s%s" % (base_label, o, f"{v:,}", tag))
        return out

    for uid, (nm, lo, hi, wage) in WANT.items():
        a = recs.get(uid)
        print("=" * 70)
        print("%s  (uid %d)   range %s - %s   wage %s" % (nm, uid, f"{lo:,}", f"{hi:,}", f"{wage:,}"))
        print("=" * 70)
        if not a:
            print("   record not found\n")
            continue
        rec = p.read_safe(a, PSTRIDE)
        lines = scan(rec, "player", lo, hi, wage)
        cp = int.from_bytes(rec[CONTRACT_PTR:CONTRACT_PTR + 8], "little")
        if 0x10000000000 < cp < 0x7FF000000000:
            lines += scan(p.read_safe(cp, 200), "contract", lo, hi, wage)
        # one level out through every pointer in the record
        for o in range(0, PSTRIDE - 7, 8):
            v = int.from_bytes(rec[o:o + 8], "little")
            if not (0x10000000000 < v < 0x7FF000000000):
                continue
            blk = p.read(v, 512)
            if blk:
                lines += scan(blk, "rec+%d->" % o, lo, hi, wage)
        if lines:
            for L in lines[:30]:
                print(L)
        else:
            print("   no field matched the range or the wage")
        print()
