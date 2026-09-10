"""Job 25 - decode db::FULL_CONTRACT using five players with known wages.

  +816 in db::ACTUAL_PLAYER is a pointer to that player's db::FULL_CONTRACT (200 bytes).
  +72 in the contract is the expiry date, packed (year<<16)|day_of_year.

Known wages: Mills 27,500  Smit 42,300  Martinez 16,000  Ferreira 13,320  Robinson 9,670
"""
import bisect, collections, datetime as dt, json, os
import memkit as mk

PVT_RVA, STRIDE, ID_OFF, CONTRACT_PTR = 0x4509828, 968, 660, 816
CSTRIDE = 200
KNOWN = {
    2002131583: ("Alex Mills",      27500, dt.date(2036, 6, 30)),
    2002133839: ("Wouter Smit",     42300, dt.date(2035, 6, 30)),
    2002181264: ("Txomin Martinez", 16000, dt.date(2035, 6, 30)),
    2000269944: ("Flavio Ferreira", 13320, dt.date(2035, 6, 30)),
    2000391880: ("Gary Robinson",    9670, dt.date(2035, 6, 30)),
}
def packed(d):
    return (d.year << 16) | ((d - dt.date(d.year, 1, 1)).days + 1)

c = json.load(open(os.path.join(mk.RESULTS, "23_contracts.json"), encoding="utf-8"))
CLUB_VT = int(c["vtables"]["db::CLUB"][0], 16)
CONT_VT = int(c["vtables"]["db::FULL_CONTRACT"][0], 16)

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    pvt = gp["base"] + PVT_RVA
    need = {pvt.to_bytes(8, "little"): "player",
            CLUB_VT.to_bytes(8, "little"): "club",
            CONT_VT.to_bytes(8, "little"): "contract"}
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
    players, clubs, contracts = (sorted(hits[k]) for k in ("player", "club", "contract"))
    print("players %d  clubs %d  contracts %d\n" % (len(players), len(clubs), len(contracts)))

    def owner(a, arr, st):
        i = bisect.bisect_right(arr, a) - 1
        return (arr[i], a - arr[i]) if 0 <= i < len(arr) and 0 <= a - arr[i] < st else (None, None)

    got = {}
    for a in players:
        u = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
        if u in KNOWN:
            got[u] = a
        if len(got) == len(KNOWN):
            break

    blobs = {}
    for uid, (nm, wage, exp) in KNOWN.items():
        pa = got.get(uid)
        if not pa:
            print("%s: record not found" % nm); continue
        cp = int.from_bytes(p.read(pa + CONTRACT_PTR, 8), "little")
        co, coff = owner(cp, contracts, CSTRIDE)
        blk = p.read_safe(cp, CSTRIDE)
        blobs[uid] = blk
        print("%-16s player 0x%x -> contract 0x%x (%s, +%s)"
              % (nm, pa, cp, "valid" if co else "NOT a contract", coff))

    print("\n=== which offset holds the wage in all five? ===")
    for o in range(0, CSTRIDE - 3):
        for w in (2, 4):
            vals = {}
            ok = True
            for uid, (nm, wage, exp) in KNOWN.items():
                b = blobs.get(uid)
                if not b:
                    ok = False; break
                v = int.from_bytes(b[o:o + w], "little")
                vals[nm] = v
                if v != wage:
                    ok = False; break
            if ok:
                print("  +%3d (u%d) == wage for ALL FIVE  <<<<<<" % (o, w * 8))

    print("\n=== offsets matching each player's wage individually ===")
    per = collections.Counter()
    for uid, (nm, wage, exp) in KNOWN.items():
        b = blobs.get(uid)
        if not b: continue
        offs = [o for o in range(CSTRIDE - 3) if int.from_bytes(b[o:o + 4], "little") == wage]
        offs2 = [o for o in range(CSTRIDE - 1) if int.from_bytes(b[o:o + 2], "little") == wage]
        for o in offs: per[("u32", o)] += 1
        for o in offs2: per[("u16", o)] += 1
        print("  %-16s wage %6d  u32 at %s  u16 at %s" % (nm, wage, offs, offs2))
    print("  offsets shared by the most players:", per.most_common(6))

    print("\n=== expiry check at +72 ===")
    for uid, (nm, wage, exp) in KNOWN.items():
        b = blobs.get(uid)
        if not b: continue
        v = int.from_bytes(b[72:76], "little")
        y, doy = v >> 16, v & 0xFFFF
        try:
            got_d = dt.date(y, 1, 1) + dt.timedelta(days=doy - 1)
        except Exception:
            got_d = None
        print("  %-16s +72 = %d -> %s   (expected %s) %s"
              % (nm, v, got_d, exp, "MATCH" if got_d == exp else "no"))

    print("\n=== club pointer inside the contract ===")
    for uid, (nm, wage, exp) in KNOWN.items():
        b = blobs.get(uid)
        if not b: continue
        found = []
        for o in range(0, CSTRIDE - 7, 8):
            v = int.from_bytes(b[o:o + 8], "little")
            cl, cf = owner(v, clubs, 368)
            if cl is not None:
                found.append((o, "0x%x" % cl, cf))
        print("  %-16s club pointers at %s" % (nm, found))

    print("\n=== full contract dump, Alex Mills ===")
    print(mk.hexdump(blobs[2002131583], 0))
    mk.jdump({str(k): {"name": KNOWN[k][0], "hex": v.hex()} for k, v in blobs.items()},
             os.path.join(mk.RESULTS, "25_contracts.json"))
