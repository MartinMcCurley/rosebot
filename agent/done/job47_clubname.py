"""Job 47 - every text field in a club record, for clubs we can identify."""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import bisect, collections, os
import memkit as mk

PVT_RVA, CLUB_VT_RVA = 0x4509828, 0x44BA518
CSTRIDE, PSTRIDE, ID_OFF, CLUB_PTR = 368, 968, 660, 912
KNOWN = {2002131583: "Alex Mills (Rangers)", 2002133839: "Wouter Smit (Rangers)",
         29179241: "Erling Haaland", 28122642: "Bukayo Saka",
         29232937: "Jude Bellingham"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base = gp["base"]
    need = {(base + PVT_RVA).to_bytes(8, "little"): "player",
            (base + CLUB_VT_RVA).to_bytes(8, "little"): "club"}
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

    def chain(a):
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

    def club_texts(ca):
        rec = p.read_safe(ca, CSTRIDE)
        out = {}
        for o in range(0, CSTRIDE - 7, 8):
            t = chain(int.from_bytes(rec[o:o + 8], "little"))
            if t:
                out[o] = t
        return out

    print("=== the club each known player points at (+%d) ===" % CLUB_PTR)
    for a in players:
        uid = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
        if uid not in KNOWN:
            continue
        cp = int.from_bytes(p.read(a + CLUB_PTR, 8) or b"\0" * 8, "little")
        i = bisect.bisect_right(clubs, cp) - 1
        ok = 0 <= i < len(clubs) and clubs[i] == cp
        print("\n%s  -> club 0x%x %s" % (KNOWN[uid], cp, "" if ok else "(NOT a club record!)"))
        if ok:
            for o, t in sorted(club_texts(cp).items()):
                print("      +%-4d %r" % (o, t))

    print("\n=== find 'Manchester United' at ANY text offset ===")
    found = []
    for ca in clubs:
        for o in (256, 264, 272, 280, 288, 296, 304, 312, 320, 328, 336, 344, 352, 360):
            t = chain(int.from_bytes(p.read(ca + o, 8) or b"\0" * 8, "little"))
            if t and "manchester" in t.lower():
                found.append((ca, o, t))
                break
    for ca, o, t in found[:10]:
        print("  0x%x +%d %r  ->  %s" % (ca, o, t, sorted(club_texts(ca).items())))
    if not found:
        print("  not found at those offsets")
