"""Job 63 - find the value offsets by cross-player agreement.

Aligned reads only, and the test is consistency: the SAME offset must hold a
plausible figure for all three players, whose ranges differ by 30x. FM rounds
for display, so accept anything that rounds to what is shown.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import os
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF, CONTRACT_PTR = 0x4509828, 968, 660, 816
WANT = {
    2000190299: ("Elyh Harrison", 550_000, 900_000),
    29216094:   ("Festy Ebosele", 16_500_000, 19_500_000),
    2002042589: ("Kai Rooney", 2_500_000, 3_700_000),
}

def rounds_to(v, shown):
    """Would FM print v as `shown`? It shows 3 significant figures-ish."""
    if v <= 0:
        return False
    step = 100_000 if shown < 10_000_000 else 100_000
    return abs(v - shown) < step * 0.75 or abs(v - shown) / shown < 0.06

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

    blobs = {}
    for uid, a in recs.items():
        rec = p.read_safe(a, PSTRIDE)
        cp = int.from_bytes(rec[CONTRACT_PTR:CONTRACT_PTR + 8], "little")
        con = p.read_safe(cp, 200) if 0x10000000000 < cp < 0x7FF000000000 else b""
        blobs[uid] = (rec, con)

    for label, idx in (("player record", 0), ("contract", 1)):
        span = PSTRIDE if idx == 0 else 200
        print("=== %s: offsets whose value fits ALL THREE players ===" % label)
        found = False
        for o in range(0, span - 3, 4):
            lows, highs = [], []
            ok_low = ok_high = True
            for uid, (nm, lo, hi) in WANT.items():
                b = blobs.get(uid, (b"", b""))[idx]
                if len(b) < o + 4:
                    ok_low = ok_high = False
                    break
                v = int.from_bytes(b[o:o + 4], "little")
                lows.append(v); highs.append(v)
                if not rounds_to(v, lo):
                    ok_low = False
                if not rounds_to(v, hi):
                    ok_high = False
            if ok_low:
                found = True
                print("  +%-4d = LOW value   %s" % (o, [f"{v:,}" for v in lows]))
            if ok_high:
                found = True
                print("  +%-4d = HIGH value  %s" % (o, [f"{v:,}" for v in highs]))
        if not found:
            print("  none")
        print()

    print("=== every aligned money-shaped u32 in each record, for eyeballing ===")
    for uid, (nm, lo, hi) in WANT.items():
        rec = blobs[uid][0]
        print("\n%s  (shown %s - %s)" % (nm, f"{lo:,}", f"{hi:,}"))
        for o in range(0, PSTRIDE - 3, 4):
            v = int.from_bytes(rec[o:o + 4], "little")
            if lo * 0.4 <= v <= hi * 2.5:
                print("     +%-4d %s" % (o, f"{v:,}"))
