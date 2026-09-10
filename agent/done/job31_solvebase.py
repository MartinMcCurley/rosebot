"""Job 31 - solve for the name-table base by consensus.

If some offset O in the player record holds a name index, then for every player
    name_record_address  ==  table_base + 32 * value_at_O
so table_base = address - 32*value must come out THE SAME for all five players.
One offset/base pair agreeing across five players is not a coincidence.
"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import collections, json, os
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

    hits = json.load(open(os.path.join(mk.RESULTS, "26_names.json"), encoding="utf-8"))["hits"]
    addrs_for = collections.defaultdict(list)
    for key, addrs in hits.items():
        w, enc = key.split("/")
        if enc != "u8":
            continue
        for a in addrs:
            a = int(a, 16)
            if rec(a - HDR) == w:
                addrs_for[w].append(a - HDR)

    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    plist = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                plist.append(r["base"] + off + i)
            off += n
    plist.sort()
    recs = {}
    for a in plist:
        u = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
        if u in PEOPLE:
            recs[u] = p.read_safe(a, STRIDE)
        if len(recs) == len(PEOPLE):
            break
    print("player records: %d\n" % len(recs))

    for role in (0, 1):
        label = ("first name", "surname")[role]
        votes = collections.defaultdict(set)
        for uid, pair in PEOPLE.items():
            b = recs.get(uid)
            if not b:
                continue
            w = pair[role]
            for A in addrs_for.get(w, []):
                for o in range(0, STRIDE - 3):
                    v = int.from_bytes(b[o:o + 4], "little")
                    if 0 < v < 5_000_000:
                        votes[(o, A - STEP * v)].add(uid)
        print("=== %s: offsets whose implied table base agrees across players ===" % label)
        best = sorted(votes.items(), key=lambda kv: -len(kv[1]))
        shown = 0
        for (o, base), uids in best:
            if len(uids) < 2:
                break
            print("  +%3d  base 0x%x  agrees for %d/%d players" % (o, base, len(uids), len(recs)))
            shown += 1
            if shown >= 8:
                break
        if not shown:
            print("  no offset agreed for two or more players")
        print()

    # verify any 5/5 hit by decoding all five names
    for role in (0, 1):
        votes = collections.defaultdict(set)
        for uid, pair in PEOPLE.items():
            b = recs.get(uid)
            if not b:
                continue
            for A in addrs_for.get(pair[role], []):
                for o in range(0, STRIDE - 3):
                    v = int.from_bytes(b[o:o + 4], "little")
                    if 0 < v < 5_000_000:
                        votes[(o, A - STEP * v)].add(uid)
        for (o, base), uids in votes.items():
            if len(uids) == len(recs):
                print("=== VERIFY %s: offset +%d, base 0x%x ===" %
                      (("first name", "surname")[role], o, base))
                for uid, pair in PEOPLE.items():
                    b = recs.get(uid)
                    v = int.from_bytes(b[o:o + 4], "little")
                    print("   %-16s index %7d -> %r (expected %r)"
                          % (pair[0] + " " + pair[1], v, rec(base + STEP * v), pair[role]))
