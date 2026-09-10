"""Job 26 - find the name string table.

Player records hold name IDs, not text. Strategy: locate the strings, find the
pointers that reference them, and see whether those pointers sit in an array -
if they do, the index into that array is the name ID, and it should appear in
the player's record.
"""
import bisect, collections, os
import memkit as mk

PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
PEOPLE = {
    2002131583: ("Alex", "Mills"),
    2002133839: ("Wouter", "Smit"),
    2002181264: ("Txomin", "Martinez"),
    2000269944: ("Flavio", "Ferreira"),
    2000391880: ("Gary", "Robinson"),
}
WORDS = sorted({w for pair in PEOPLE.values() for w in pair})

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    pvt = gp["base"] + PVT_RVA

    need = {pvt.to_bytes(8, "little"): ("__player__", "vt")}
    for w in WORDS:
        need[w.encode("utf-8") + b"\x00"] = (w, "u8")
        need[w.encode("utf-16-le") + b"\x00\x00"] = (w, "u16")

    hits = collections.defaultdict(list)
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for nd, key in need.items():
                al = 8 if key[1] == "vt" else 1
                for i in mk.find_needle(d, nd, align=al):
                    if len(hits[key]) < 20000:
                        hits[key].append(a0 + i)
            off += n
    players = sorted(hits[("__player__", "vt")])
    print("player records: %d\n" % len(players))
    print("=== raw string hits ===")
    for w in WORDS:
        print("  %-10s utf8 %4d   utf16 %4d" % (w, len(hits[(w, "u8")]), len(hits[(w, "u16")])))

    # A name table is a place where MANY different names live close together.
    print("\n=== clustering: addresses where several different names sit within 256KB ===")
    tagged = []
    for w in WORDS:
        for enc in ("u8", "u16"):
            for a in hits[(w, enc)]:
                tagged.append((a, w, enc))
    tagged.sort()
    best = []
    i = 0
    while i < len(tagged):
        j = i
        names = set()
        while j < len(tagged) and tagged[j][0] - tagged[i][0] < 262144:
            names.add(tagged[j][1]); j += 1
        if len(names) >= 5:
            best.append((len(names), tagged[i][0], tagged[j - 1][0], sorted(names)))
        i += 1
    best.sort(reverse=True)
    seen = []
    for n, lo, hi, nm in best:
        if any(abs(lo - s) < 262144 for s in seen):
            continue
        seen.append(lo)
        print("  %d distinct names in 0x%x..0x%x : %s" % (n, lo, hi, nm))
        if len(seen) >= 6:
            break

    print("\n=== context around each 'Mills' hit ===")
    for enc in ("u8", "u16"):
        for a in hits[("Mills", enc)][:6]:
            lo = (a - 48) & ~0xF
            print("\n  %s @ 0x%x" % (enc, a))
            print(mk.hexdump(p.read_safe(lo, 160), lo))

    # who points at these strings?
    print("\n=== pointers referencing the 'Mills' / 'Smit' strings ===")
    targets = {}
    for w in ("Mills", "Smit", "Robinson"):
        for enc in ("u8", "u16"):
            for a in hits[(w, enc)][:40]:
                targets[a.to_bytes(8, "little")] = (w, enc, a)
    refs = collections.defaultdict(list)
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for nd, key in targets.items():
                for i in mk.find_needle(d, nd, align=8):
                    if len(refs[key]) < 200:
                        refs[key].append(r["base"] + off + i)
            off += n
    for key, locs in list(refs.items())[:14]:
        w, enc, a = key
        print("  %-9s %-4s string 0x%x <- %d pointer(s) %s"
              % (w, enc, a, len(locs), ["0x%x" % x for x in locs[:5]]))
        for L in locs[:2]:
            lo = (L - 64) & ~0xF
            print(mk.hexdump(p.read_safe(lo, 176), lo))
    mk.jdump({"hits": {"%s/%s" % k: ["0x%x" % a for a in v[:500]] for k, v in hits.items()
                       if k[0] != "__player__"},
              "refs": {"%s/%s/0x%x" % k: ["0x%x" % a for a in v] for k, v in refs.items()}},
             os.path.join(mk.RESULTS, "26_names.json"))
