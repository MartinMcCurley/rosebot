"""Job 46 - club names, and the player -> club link.

db::CLUB: 46,413 instances, 368-byte stride (from job 23).
Clubs almost certainly carry their name through the same 2-hop chain the player
names use, so sweep every offset in a club record looking for it, then find how
a player points at his club.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import bisect, collections, os
import memkit as mk

PVT_RVA = 0x4509828
CLUB_VT_RVA = 0x44BA518
CSTRIDE, PSTRIDE, ID_OFF = 368, 968, 660
CONTRACT_PTR = 816
KNOWN = {2002131583: "Alex Mills", 2002133839: "Wouter Smit"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base = gp["base"]
    pvt, cvt = base + PVT_RVA, base + CLUB_VT_RVA
    print("game_plugin.dll 0x%x\n  player vtable 0x%x\n  club   vtable 0x%x\n" % (base, pvt, cvt))

    need = {pvt.to_bytes(8, "little"): "player", cvt.to_bytes(8, "little"): "club"}
    hits = collections.defaultdict(list)
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for nd, lab in need.items():
                for i in mk.find_needle(d, nd, align=8):
                    hits[lab].append(r["base"] + off + i)
            off += n
    players, clubs = sorted(hits["player"]), sorted(hits["club"])
    print("players %d   clubs %d\n" % (len(players), len(clubs)))
    if not clubs:
        raise SystemExit("club vtable not found - RVA is stale, re-run job05")

    def chain(a):
        """The 2-hop name chain: ptr -> obj -> [obj+0] -> len,u8 text."""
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
        if len(t) < n:
            return None
        try:
            s = t.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return s if s.strip() else None

    print("=== which offsets in a club record resolve to text? ===")
    votes = collections.Counter()
    samples = collections.defaultdict(list)
    for ca in clubs[:400]:
        rec = p.read_safe(ca, CSTRIDE)
        for o in range(0, CSTRIDE - 7, 8):
            t = chain(int.from_bytes(rec[o:o + 8], "little"))
            if t:
                votes[o] += 1
                if len(samples[o]) < 6:
                    samples[o].append(t)
    for o, c in votes.most_common(10):
        print("  +%-4d %4d/400 clubs   e.g. %s" % (o, c, samples[o]))

    name_off = votes.most_common(1)[0][0] if votes else None
    if name_off is None:
        raise SystemExit("no club name offset found")
    print("\nusing +%d as the club name\n" % name_off)

    # index every club by name
    byname = {}
    club_of_addr = {}
    for ca in clubs:
        t = chain(int.from_bytes(p.read(ca + name_off, 8) or b"\0" * 8, "little"))
        if t:
            byname.setdefault(t, []).append(ca)
            club_of_addr[ca] = t
    print("clubs with a readable name: %d" % len(club_of_addr))
    for want in ("Manchester United", "Rangers", "Celtic", "Liverpool"):
        got = [k for k in byname if want.lower() in k.lower()][:4]
        print("  %-18s -> %s" % (want, [(k, ["0x%x" % a for a in byname[k][:2]]) for k in got]))

    # how does a player reference his club?
    print("\n=== player -> club link ===")
    for a in players:
        uid = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
        if uid not in KNOWN:
            continue
        rec = p.read_safe(a, PSTRIDE)
        found = []
        for o in range(0, PSTRIDE - 7, 8):
            v = int.from_bytes(rec[o:o + 8], "little")
            i = bisect.bisect_right(clubs, v) - 1
            if 0 <= i < len(clubs) and 0 <= v - clubs[i] < CSTRIDE:
                found.append((o, v - clubs[i], club_of_addr.get(clubs[i], "?")))
        print("  %-12s direct club pointers: %s" % (KNOWN[uid], found or "none"))
        # via the contract
        cp = int.from_bytes(rec[CONTRACT_PTR:CONTRACT_PTR + 8], "little")
        cblk = p.read_safe(cp, 200)
        cf = []
        for o in range(0, 200 - 7, 8):
            v = int.from_bytes(cblk[o:o + 8], "little")
            i = bisect.bisect_right(clubs, v) - 1
            if 0 <= i < len(clubs) and 0 <= v - clubs[i] < CSTRIDE:
                cf.append((o, v - clubs[i], club_of_addr.get(clubs[i], "?")))
        print("  %-12s club pointers inside his contract: %s" % (KNOWN[uid], cf or "none"))
    mk.jdump({"name_off": name_off, "clubs": len(club_of_addr),
              "sample": dict(list(byname.items())[:50])},
             os.path.join(mk.RESULTS, "46_clubs.json"))
