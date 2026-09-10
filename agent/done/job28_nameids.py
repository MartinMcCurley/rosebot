"""Job 28 - find the name table's extent and the name-ID fields in the player record.

The table is a flat array of 32-byte records:
    +0 u32 len+9 | +4 u32 = 695 | +8 u32 weight | +12 u32 len | +16 char[16]
so index = (record_addr - table_base) / 32, and that index should be what the
player record stores.
"""
import json, os
import memkit as mk

STEP, HDR = 32, 16
PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
PEOPLE = {
    2002131583: ("Alex", "Mills"),
    2002133839: ("Wouter", "Smit"),
    2002181264: ("Txomin", "Martinez"),
    2000269944: ("Flavio", "Ferreira"),
    2000391880: ("Gary", "Robinson"),
}
SEED = 0x2b7d347d080          # the 'Txomin' record, from job 27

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
            return t.decode("utf-8")
        except UnicodeDecodeError:
            return None

    lo = SEED
    while True:
        if rec(lo - STEP) is None:
            break
        lo -= STEP
        if SEED - lo > 40_000_000:
            break
    hi = SEED
    while True:
        if rec(hi + STEP) is None:
            break
        hi += STEP
        if hi - SEED > 40_000_000:
            break
    n = (hi - lo) // STEP + 1
    print("table 0x%x .. 0x%x   %d records (%.1f KB)" % (lo, hi, n, (hi - lo) / 1024))
    print("first 8: %s" % [rec(lo + i * STEP) for i in range(8)])
    print("last  8: %s" % [rec(hi - i * STEP) for i in range(7, -1, -1)])

    # index every name in the table so we can look words up
    index = {}
    for i in range(n):
        t = rec(lo + i * STEP)
        if t:
            index.setdefault(t, []).append(i)
    print("distinct strings in table: %d" % len(index))

    words = sorted({w for pair in PEOPLE.values() for w in pair})
    print("\n=== our players' names, and their index in this table ===")
    for w in words:
        print("  %-10s -> %s" % (w, index.get(w, "NOT IN THIS TABLE")))

    # find the player records and hunt those indices inside them
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    pvt = gp["base"] + PVT_RVA
    needle = pvt.to_bytes(8, "little")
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
            recs[u] = p.read_safe(a, STRIDE)
        if len(recs) == len(PEOPLE):
            break
    print("\nfound %d/%d player records" % (len(recs), len(PEOPLE)))

    print("\n=== offsets in the player record holding a matching name index ===")
    hitmap = {}
    for uid, (first, last) in PEOPLE.items():
        b = recs.get(uid)
        if not b:
            continue
        for label, w in (("first", first), ("last", last)):
            for idx in index.get(w, []):
                for width in (2, 4):
                    for o in range(STRIDE - width):
                        if int.from_bytes(b[o:o + width], "little") == idx:
                            hitmap.setdefault((label, width, o), set()).add(uid)
    for (label, width, o), uids in sorted(hitmap.items(), key=lambda kv: -len(kv[1])):
        if len(uids) >= 2:
            print("  %-5s name index at +%3d (u%d) matches %d/%d players"
                  % (label, o, width * 8, len(uids), len(recs)))

    # also record the pointer fields, in case the record points straight at the string
    print("\n=== does any pointer in the record land inside the name table? ===")
    for uid, (first, last) in PEOPLE.items():
        b = recs.get(uid)
        if not b:
            continue
        found = []
        for o in range(0, STRIDE - 7, 8):
            v = int.from_bytes(b[o:o + 8], "little")
            if lo <= v <= hi + STEP:
                found.append((o, "0x%x" % v, (v - lo) // STEP, rec(v - (v - lo) % STEP)))
        print("  %-16s %s" % (PEOPLE[uid][0] + " " + PEOPLE[uid][1], found))

    mk.jdump({"table_lo": "0x%x" % lo, "table_hi": "0x%x" % hi, "count": n,
              "sample": {w: index.get(w, []) for w in words}},
             os.path.join(mk.RESULTS, "28_nametable.json"))
