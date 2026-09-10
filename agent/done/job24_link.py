"""Job 24 - link a player to his contract, and read wage + expiry.

Anchors: contract expiry dates, packed the same way as DOB ((year<<16)|day_of_year).
  Mills expires 30.06.2036 -> 133431478
  Smit  expires 30.06.2035 -> 133365941
Those are rare 32-bit values, so any hit is meaningful.
"""
import bisect, collections, os
import memkit as mk

PLAYER_VT_RVA = 0x4509828
STRIDE, ID_OFF = 968, 660
CONTRACT_VT = None          # resolved from results/23_contracts.json
CSTRIDE = 200
MILLS, SMIT = 2002131583, 2002133839
EXPIRY = {133431478: "Mills expiry 30.06.2036", 133365941: "Smit expiry 30.06.2035"}
WAGES = {27500: "Mills wage", 42300: "Smit wage"}

import json
c = json.load(open(os.path.join(mk.RESULTS, "23_contracts.json"), encoding="utf-8"))
CONTRACT_VT = int(c["vtables"]["db::FULL_CONTRACT"][0], 16)
print("db::FULL_CONTRACT vtable 0x%x" % CONTRACT_VT)

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    pvt = gp["base"] + PLAYER_VT_RVA
    print("game_plugin.dll 0x%x  player vtable 0x%x" % (gp["base"], pvt))

    needles = {pvt.to_bytes(8, "little"): "player",
               CONTRACT_VT.to_bytes(8, "little"): "contract"}
    for v, lab in EXPIRY.items():
        needles[v.to_bytes(4, "little")] = lab

    hits = collections.defaultdict(list)
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for nd, lab in needles.items():
                al = 8 if lab in ("player", "contract") else 4
                for i in mk.find_needle(data, nd, align=al):
                    hits[lab].append(a0 + i)
            off += n

    players = sorted(hits["player"]); contracts = sorted(hits["contract"])
    print("players %d   contracts %d" % (len(players), len(contracts)))
    for lab in EXPIRY.values():
        print("%-28s %d hit(s): %s" % (lab, len(hits[lab]), ["0x%x" % x for x in hits[lab][:8]]))

    def owner(addr, arr, stride):
        i = bisect.bisect_right(arr, addr) - 1
        if 0 <= i < len(arr) and 0 <= addr - arr[i] < stride:
            return arr[i], addr - arr[i]
        return None, None

    print("\n=== where do the expiry dates live? ===")
    for lab in EXPIRY.values():
        for h in hits[lab][:20]:
            co, off = owner(h, contracts, CSTRIDE)
            po, poff = owner(h, players, STRIDE)
            if co:
                print("  %-28s 0x%x -> FULL_CONTRACT at 0x%x, offset +%d" % (lab, h, co, off))
            elif po:
                print("  %-28s 0x%x -> PLAYER record at 0x%x, offset +%d" % (lab, h, po, poff))
            else:
                print("  %-28s 0x%x -> unowned" % (lab, h))

    # find Mills' record, then see if it points into a contract
    mills_addr = None
    for a in players:
        d = p.read(a + ID_OFF, 4)
        if len(d) == 4 and int.from_bytes(d, "little") == MILLS:
            mills_addr = a
            break
    print("\nMills record @ 0x%x" % mills_addr)
    rec = p.read_safe(mills_addr, STRIDE)
    print("=== pointers inside Mills' record that land in a known object ===")
    for o in range(0, STRIDE - 7, 8):
        v = int.from_bytes(rec[o:o + 8], "little")
        if v < 0x10000000000 or v > 0x7FF000000000:
            continue
        co, coff = owner(v, contracts, CSTRIDE)
        po, poff = owner(v, players, STRIDE)
        if co is not None:
            print("  record +%3d -> 0x%x  = FULL_CONTRACT 0x%x +%d" % (o, v, co, coff))
        elif po is not None and po != mills_addr:
            print("  record +%3d -> 0x%x  = another PLAYER 0x%x +%d" % (o, v, po, poff))

    # and the reverse: any contract holding a pointer to Mills, or his uid
    print("\n=== contracts referencing Mills (uid or pointer) ===")
    uidb = MILLS.to_bytes(4, "little")
    ptrb = mills_addr.to_bytes(8, "little")
    found = 0
    for ca in contracts:
        blk = p.read(ca, CSTRIDE)
        if len(blk) < CSTRIDE:
            continue
        i = blk.find(uidb)
        j = blk.find(ptrb)
        if i != -1 or j != -1:
            found += 1
            print("\n  contract 0x%x  (uid at +%s, ptr at +%s)"
                  % (ca, i if i != -1 else "-", j if j != -1 else "-"))
            print(mk.hexdump(blk, ca))
            for w, lab in WAGES.items():
                k = blk.find(w.to_bytes(4, "little"))
                if k != -1:
                    print("    %s (%d) at +%d" % (lab, w, k))
            for e, lab in EXPIRY.items():
                k = blk.find(e.to_bytes(4, "little"))
                if k != -1:
                    print("    %s at +%d" % (lab, k))
            if found >= 3:
                break
    if not found:
        print("  none - the link must go the other way or through an index")
