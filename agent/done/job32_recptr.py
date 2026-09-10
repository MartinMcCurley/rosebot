"""Job 32 - last name attempt: does anything point at the name RECORD start?

Earlier searches looked for pointers to the text inside a record (record+16).
This looks for pointers to the record itself, and to the record start +/- a few
words, across all memory. Ten needles, one sweep.
"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import collections, json, os
import memkit as mk

HDR = 16
PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
PEOPLE = {
    2002131583: ("Alex", "Mills"), 2002133839: ("Wouter", "Smit"),
    2002181264: ("Txomin", "Martinez"), 2000269944: ("Flavio", "Ferreira"),
    2000391880: ("Gary", "Robinson"),
}
WORDS = {"Txomin", "Wouter", "Smit", "Robinson", "Mills", "Martinez", "Flavio"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    def rec(base):
        d = p.read(base, HDR)
        if len(d) < HDR:
            return None
        if int.from_bytes(d[0:4], "little") != int.from_bytes(d[12:16], "little") + 9:
            return None
        ln = int.from_bytes(d[12:16], "little")
        if not (0 < ln <= 40):
            return None
        t = p.read(base + HDR, ln)
        try:
            return t.decode("utf-8") if len(t) == ln else None
        except UnicodeDecodeError:
            return None

    hits = json.load(open(os.path.join(mk.RESULTS, "26_names.json"), encoding="utf-8"))["hits"]
    targets = {}
    for key, addrs in hits.items():
        w, enc = key.split("/")
        if enc != "u8" or w not in WORDS:
            continue
        for a in addrs:
            a = int(a, 16)
            if rec(a - HDR) == w:
                targets[(a - HDR).to_bytes(8, "little")] = (w, a - HDR)
    print("searching for pointers to %d name records\n" % len(targets))

    refs = collections.defaultdict(list)
    pl = []
    pvt = None
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    pvt = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for nd, key in targets.items():
                for i in mk.find_needle(d, nd, align=8):
                    refs[key].append(a0 + i)
            for i in mk.find_needle(d, pvt, align=8):
                pl.append(a0 + i)
            off += n

    total = sum(len(v) for v in refs.values())
    print("=== pointer references to name records: %d total ===" % total)
    for (w, a), locs in sorted(refs.items()):
        print("  %-10s record 0x%x  <- %d pointer(s) %s"
              % (w, a, len(locs), ["0x%x" % x for x in locs[:6]]))

    if total:
        import bisect
        pl.sort()
        for (w, a), locs in list(refs.items())[:6]:
            for L in locs[:3]:
                i = bisect.bisect_right(pl, L) - 1
                inside = (0 <= i < len(pl) and 0 <= L - pl[i] < STRIDE)
                print("\n  ptr at 0x%x -> %s%s" % (L, w,
                      "  INSIDE player record 0x%x at +%d" % (pl[i], L - pl[i]) if inside else ""))
                lo = (L - 64) & ~0xF
                print(mk.hexdump(p.read_safe(lo, 176), lo))
    else:
        print("\nNothing points at a name record. Names are resolved some other way -")
        print("most likely rebuilt on demand from the nation name pools, which would")
        print("mean there is no stored per-player name to read at all.")
