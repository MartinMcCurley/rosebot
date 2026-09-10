"""Job 15 - dump records for all five labelled players."""

import os
import memkit as mk

VT, STRIDE, ID_OFF = 0x7FFEB34D9828, 968, 660
WANT = {
    2002131583: "Alex Mills (DC/DM/MC)",
    2002133839: "Wouter Smit (GK)",
    2002181264: "Txomin Martinez (D RLC)",
    2000269944: "Flavio Ferreira (ST)",
    2000391880: "Gary Robinson (GK)",
}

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
    out = {}
    for a in sorted(addrs):
        d = p.read_safe(a, STRIDE)
        if len(d) != STRIDE:
            continue
        uid = int.from_bytes(d[ID_OFF:ID_OFF + 4], "little")
        if uid in WANT:
            out[str(uid)] = {"label": WANT[uid], "addr": "0x%x" % a, "hex": d.hex()}
            print("%-26s uid %-11d @ 0x%x" % (WANT[uid], uid, a))
    print("\nfound %d/%d" % (len(out), len(WANT)))
    for u in WANT:
        if str(u) not in out:
            print("  MISSING uid %d (%s)" % (u, WANT[u]))
    mk.jdump(out, os.path.join(mk.RESULTS, "15_five_players.json"))
