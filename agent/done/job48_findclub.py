"""Job 48 - reverse-walk from the club NAME string to whatever object owns it.

We know the name chain shape now: some field points at (record+12), where that
address holds u32 length then UTF-8 text. So:
  1. find the text "Manchester United"
  2. its chain address is text-4
  3. find pointers to text-4  -> that is the little holder object
  4. find pointers to the holder -> that is the owning record, and the offset
     tells us which field it is
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import bisect, collections, os
import memkit as mk

PVT_RVA, CLUB_VT_RVA = 0x4509828, 0x44BA518
WANTS = ["Manchester United", "Rangers", "Celtic"]

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base = gp["base"]
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)

    def sweep(needles):
        out = collections.defaultdict(list)
        for r in regions:
            off = 0
            while off < r["size"]:
                n = min(64 << 20, r["size"] - off)
                d = p.read(r["base"] + off, n)
                if len(d) < n:
                    d = p.read_safe(r["base"] + off, n)
                a0 = r["base"] + off
                for nd, (lab, al) in needles.items():
                    for i in mk.find_needle(d, nd, align=al):
                        if len(out[lab]) < 40000:
                            out[lab].append(a0 + i)
                off += n
        return out

    # pass 1: the strings, plus the player and club vtables
    n1 = {(base + PVT_RVA).to_bytes(8, "little"): ("player", 8),
          (base + CLUB_VT_RVA).to_bytes(8, "little"): ("club", 8)}
    for w in WANTS:
        n1[w.encode("utf-8") + b"\x00"] = (w, 1)
    h1 = sweep(n1)
    players, clubs = sorted(h1["player"]), sorted(h1["club"])
    print("players %d  clubs %d" % (len(players), len(clubs)))

    chain_addrs = {}
    for w in WANTS:
        good = []
        for a in h1[w]:
            ln = int.from_bytes(p.read(a - 4, 4) or b"\0" * 4, "little")
            if ln == len(w):
                good.append(a - 4)
        chain_addrs[w] = good
        print("  %-20s %4d raw hits, %3d are name records" % (w, len(h1[w]), len(good)))

    # pass 2: who points at those chain addresses
    n2 = {}
    for w, addrs in chain_addrs.items():
        for a in addrs[:25]:
            n2[a.to_bytes(8, "little")] = ("H|%s|%x" % (w, a), 8)
    h2 = sweep(n2) if n2 else {}
    holders = collections.defaultdict(list)
    for lab, locs in h2.items():
        w = lab.split("|")[1]
        holders[w].extend(locs)
    for w in WANTS:
        print("  %-20s holder objects: %d" % (w, len(holders[w])))

    # pass 3: who points at the holders
    n3 = {}
    for w, locs in holders.items():
        for L in locs[:25]:
            n3[L.to_bytes(8, "little")] = ("O|%s|%x" % (w, L), 8)
    h3 = sweep(n3) if n3 else {}
    print("\n=== owners ===")
    for lab, locs in sorted(h3.items()):
        w = lab.split("|")[1]
        for L in locs[:6]:
            i = bisect.bisect_right(clubs, L) - 1
            inclub = 0 <= i < len(clubs) and 0 <= L - clubs[i] < 368
            j = bisect.bisect_right(players, L) - 1
            inplayer = 0 <= j < len(players) and 0 <= L - players[j] < 968
            tag = ""
            if inclub:
                tag = "db::CLUB 0x%x +%d" % (clubs[i], L - clubs[i])
            elif inplayer:
                tag = "PLAYER 0x%x +%d" % (players[j], L - players[j])
            print("  %-20s ptr at 0x%x  %s" % (w, L, tag or "(unowned object)"))
