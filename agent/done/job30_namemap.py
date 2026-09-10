"""Job 30 - the name table is a chunked array; find its block map.

The block holding 'Txomin' is exactly 2048 records x 32 bytes = 64 KB. That is a
deque-style chunked array, so somewhere there is an array of block pointers and
a name ID resolves as blocks[id // 2048] + (id % 2048) * 32.
"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import collections, os
import memkit as mk

STEP, HDR, PER_BLOCK = 32, 16, 2048
PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
BLOCK = 0x2b7d347b020          # first record of the block containing 'Txomin'
PEOPLE = {
    2002131583: ("Alex", "Mills"), 2002133839: ("Wouter", "Smit"),
    2002181264: ("Txomin", "Martinez"), 2000269944: ("Flavio", "Ferreira"),
    2000391880: ("Gary", "Robinson"),
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    def rec(base):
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

    # which of our surnames exist as real name records anywhere?
    print("=== are our surnames present as name-table records? ===")
    import json
    hits = json.load(open(os.path.join(mk.RESULTS, "26_names.json"), encoding="utf-8"))["hits"]
    surname_recs = collections.defaultdict(list)
    for key, addrs in hits.items():
        w, enc = key.split("/")
        if enc != "u8":
            continue
        for a in addrs:
            a = int(a, 16)
            if rec(a - HDR) == w:
                surname_recs[w].append(a - HDR)
    for w in sorted(surname_recs):
        print("  %-10s %d record(s): %s" % (w, len(surname_recs[w]),
                                            ["0x%x" % x for x in surname_recs[w][:6]]))
    for w in sorted({x for pair in PEOPLE.values() for x in pair}):
        if w not in surname_recs:
            print("  %-10s no name-table record" % w)

    # find the block map: who points at this 64 KB block?
    print("\n=== searching for pointers to the name block ===")
    cands = [BLOCK, BLOCK - 0x20, BLOCK & ~0xFFFF]
    needles = {c.to_bytes(8, "little"): c for c in cands}
    found = collections.defaultdict(list)
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for nd, c in needles.items():
                for i in mk.find_needle(d, nd, align=8):
                    found[c].append(r["base"] + off + i)
            off += n
    for c, locs in found.items():
        print("  0x%x referenced %d time(s): %s" % (c, len(locs), ["0x%x" % x for x in locs[:6]]))

    print("\n=== do the neighbours of those pointers look like more name blocks? ===")
    for c, locs in found.items():
        for L in locs[:4]:
            near = []
            for k in range(-6, 7):
                v = int.from_bytes(p.read(L + k * 8, 8) or b"\0" * 8, "little")
                t = rec(v + 0x20) or rec(v)
                near.append((k, "0x%x" % v, t))
            good = sum(1 for _, _, t in near if t)
            print("\n  pointer at 0x%x (to 0x%x): %d/13 neighbours are name blocks"
                  % (L, c, good))
            if good >= 4:
                for k, v, t in near:
                    print("     %+3d %s %r" % (k, v, t))
