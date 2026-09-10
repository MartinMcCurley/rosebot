"""Job 29 - the name table is chunked, so test the pointer hypothesis instead.

Each 64 KB block holds 2,048 32-byte name records, so there is no global index.
That means the player record most likely holds a POINTER to the name record (or
reaches one in a step or two), not an integer ID.
"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os
import memkit as mk

STEP, HDR = 32, 16
PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
PEOPLE = {
    2002131583: ("Alex", "Mills"), 2002133839: ("Wouter", "Smit"),
    2002181264: ("Txomin", "Martinez"), 2000269944: ("Flavio", "Ferreira"),
    2000391880: ("Gary", "Robinson"),
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    def rec(base):
        """Is `base` the start of a name record? Return its text if so."""
        d = p.read(base, HDR)
        if len(d) < HDR:
            return None
        size = int.from_bytes(d[0:4], "little")
        ln = int.from_bytes(d[12:16], "little")
        if not (0 < ln <= 15) or size != ln + 9:
            return None
        t = p.read(base + HDR, ln)
        if len(t) < ln:
            return None
        try:
            s = t.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return s if s.strip() else None

    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    addrs = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            m = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, m)
            if len(d) < m:
                d = p.read_safe(r["base"] + off, m)
            for i in mk.find_needle(d, needle, align=8):
                addrs.append(r["base"] + off + i)
            off += m
    recs = {}
    for a in sorted(addrs):
        u = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
        if u in PEOPLE:
            recs[u] = (a, p.read_safe(a, STRIDE))
        if len(recs) == len(PEOPLE):
            break
    print("player records found: %d\n" % len(recs))

    print("=== depth 1: pointers in the record that ARE name records ===")
    hits = {}
    for uid, (a, b) in recs.items():
        first, last = PEOPLE[uid]
        for o in range(0, STRIDE - 7, 8):
            v = int.from_bytes(b[o:o + 8], "little")
            if not (0x10000000000 < v < 0x7FF000000000):
                continue
            for delta, tag in ((0, "record"), (-HDR, "text")):
                t = rec(v + delta)
                if t:
                    hits.setdefault(o, []).append((uid, t, tag))
                    break
    for o, lst in sorted(hits.items()):
        print("  +%3d : %s" % (o, [(PEOPLE[u][0] + " " + PEOPLE[u][1], t, g) for u, t, g in lst]))

    print("\n=== depth 2: pointers to a struct that then points at a name ===")
    for uid, (a, b) in recs.items():
        first, last = PEOPLE[uid]
        found = []
        for o in range(0, STRIDE - 7, 8):
            v = int.from_bytes(b[o:o + 8], "little")
            if not (0x10000000000 < v < 0x7FF000000000):
                continue
            blk = p.read(v, 256)
            for k in range(0, len(blk) - 7, 8):
                w = int.from_bytes(blk[k:k + 8], "little")
                if not (0x10000000000 < w < 0x7FF000000000):
                    continue
                t = rec(w) or rec(w - HDR)
                if t and t in (first, last):
                    found.append((o, k, t))
        print("  %-16s %s" % (first + " " + last, found[:8] or "none"))
