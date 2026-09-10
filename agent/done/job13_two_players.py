"""Job 13 - dump the full 968-byte record for two known players."""

import os
import memkit as mk

VT, STRIDE, ID_OFF = 0x7FFEB34D9828, 968, 660
WANT = {2002131583: "Alex Mills (DC/DM/MC)", 2002133839: "Wouter Smit (GK)"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    needle = VT.to_bytes(8, "little")
    addrs = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                addrs.append(r["base"] + off + i)
            off += n
    addrs.sort()
    print("%d records" % len(addrs))
    out = {}
    for a in addrs:
        d = p.read_safe(a, STRIDE)
        if len(d) != STRIDE:
            continue
        uid = int.from_bytes(d[ID_OFF:ID_OFF + 4], "little")
        if uid in WANT:
            out[str(uid)] = {"label": WANT[uid], "addr": "0x%x" % a, "hex": d.hex()}
            print("\n=== %s  uid %d @ 0x%x ===" % (WANT[uid], uid, a))
            print("positions +336 : %s" % " ".join("%2d" % b for b in d[336:351]))
            print("attrs raw +351 : %s" % " ".join("%3d" % b for b in d[351:405]))
            print("attrs disp     : %s" % " ".join("%3d" % (int((b + 2.5) // 5) or 1) for b in d[351:405]))
            if len(out) == len(WANT):
                break
    missing = [u for u in WANT if str(u) not in out]
    if missing:
        print("\nNOT FOUND: %s" % missing)
    mk.jdump(out, os.path.join(mk.RESULTS, "13_two_players.json"))
    print("\nwrote results/13_two_players.json")
