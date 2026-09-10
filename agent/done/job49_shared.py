"""Job 49 - find the club pointer by intersection, not by sweeping.

All five labelled players are at Rangers. So any offset holding the SAME pointer
in all five records points at something they share - club, league, nation. No
memory sweep needed; just read five records and compare.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import collections, os
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF = 0x4509828, 968, 660
RANGERS = {2002131583: "Alex Mills", 2002133839: "Wouter Smit",
           2002181264: "Txomin Martinez", 2000269944: "Flavio Ferreira",
           2000391880: "Gary Robinson"}
OTHERS = {29179241: "Haaland", 29232937: "Bellingham", 28122642: "Saka"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    recs, other = {}, {}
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
                if u in RANGERS:
                    recs[u] = p.read_safe(a, PSTRIDE)
                elif u in OTHERS:
                    other[u] = p.read_safe(a, PSTRIDE)
            off += n
    print("Rangers records %d/5, comparison records %d/3\n" % (len(recs), len(other)))

    def chain(a):
        if not (0x10000000000 < a < 0x7FF000000000):
            return None
        b = int.from_bytes(p.read(a, 8) or b"\0" * 8, "little")
        if not (0x10000000000 < b < 0x7FF000000000):
            return None
        h = p.read(b, 4)
        if len(h) < 4:
            return None
        n = int.from_bytes(h, "little")
        if not (0 < n <= 80):
            return None
        t = p.read(b + 4, n)
        try:
            return t.decode("utf-8") if len(t) == n else None
        except UnicodeDecodeError:
            return None

    print("=== offsets where all five Rangers players hold the SAME pointer ===")
    shared = []
    for o in range(0, PSTRIDE - 7, 8):
        vals = {int.from_bytes(b[o:o + 8], "little") for b in recs.values()}
        if len(vals) != 1:
            continue
        v = vals.pop()
        if not (0x10000000000 < v < 0x7FF000000000):
            continue
        diff = {int.from_bytes(b[o:o + 8], "little") for b in other.values()}
        shared.append((o, v, len(diff & {v}) == 0))
        print("  +%-4d -> 0x%x   %s" % (o, v, "and DIFFERENT for the three non-Rangers players"
                                        if len(diff & {v}) == 0 else "(but shared with them too)"))
    if not shared:
        print("  none")

    print("\n=== what do those shared objects contain? ===")
    for o, v, distinctive in shared:
        texts = {}
        blk = p.read_safe(v, 512)
        for k in range(0, 512 - 7, 8):
            t = chain(int.from_bytes(blk[k:k + 8], "little"))
            if t:
                texts[k] = t
        print("\n  player+%d -> 0x%x  %s" % (o, v, "<-- Rangers-only" if distinctive else ""))
        for k, t in sorted(texts.items())[:14]:
            print("        +%-4d %r" % (k, t))
        if not texts:
            print("        (no text found in the first 512 bytes)")

    print("\n=== and for the comparison players, what is at those offsets? ===")
    for o, v, _ in shared:
        line = []
        for u, b in other.items():
            w = int.from_bytes(b[o:o + 8], "little")
            blk = p.read_safe(w, 512)
            t = None
            for k in range(0, 512 - 7, 8):
                t = chain(int.from_bytes(blk[k:k + 8], "little"))
                if t:
                    break
            line.append("%s=%r" % (OTHERS[u], t))
        print("  +%-4d %s" % (o, ", ".join(line)))
