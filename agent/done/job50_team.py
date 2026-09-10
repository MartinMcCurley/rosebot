"""Job 50 - identify the object at player+304 and walk it to the club name.

RTTI works in reverse too: the pointer just before a vtable is its
CompleteObjectLocator, which names the class. So instead of guessing what
player+304 points at, ask the binary.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import bisect, collections, os
import memkit as mk

PVT_RVA, CLUB_VT_RVA = 0x4509828, 0x44BA518
PSTRIDE, ID_OFF, TEAM_PTR = 968, 660, 304
CSTRIDE, CLUB_NAME = 368, 256
PROBE = {2002131583: "Alex Mills (Rangers)", 29179241: "Haaland",
         29232937: "Bellingham", 28122642: "Saka", 2000391880: "Robinson (Rangers)"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]

    def classname(vt):
        """vtable -> class name, via the CompleteObjectLocator before it."""
        col = int.from_bytes(p.read(vt - 8, 8) or b"\0" * 8, "little")
        if not (base <= col < base + size):
            return None
        h = p.read(col, 24)
        if len(h) < 24:
            return None
        td = base + int.from_bytes(h[12:16], "little")
        nm = p.read(td + 16, 128)
        if not nm:
            return None
        nm = nm.split(b"\x00")[0].decode("ascii", "replace")
        if not nm.startswith(".?A"):
            return None
        s = nm[4:].rstrip("@")
        parts = [x for x in s.split("@") if x]
        return "::".join(reversed(parts)) if parts else nm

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
        try:
            return t.decode("utf-8") if len(t) == n else None
        except UnicodeDecodeError:
            return None

    needle = (base + PVT_RVA).to_bytes(8, "little")
    cneedle = (base + CLUB_VT_RVA).to_bytes(8, "little")
    recs, clubs = {}, []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for i in mk.find_needle(d, cneedle, align=8):
                clubs.append(a0 + i)
            for i in mk.find_needle(d, needle, align=8):
                a = a0 + i
                u = int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little")
                if u in PROBE:
                    recs[u] = a
            off += n
    clubs.sort()
    print("clubs %d, probe records %d\n" % (len(clubs), len(recs)))

    for uid, label in PROBE.items():
        a = recs.get(uid)
        if not a:
            continue
        t = int.from_bytes(p.read(a + TEAM_PTR, 8) or b"\0" * 8, "little")
        vt = int.from_bytes(p.read(t, 8) or b"\0" * 8, "little")
        cls = classname(vt)
        print("%-24s +304 -> 0x%x   class = %s" % (label, t, cls))
        blk = p.read_safe(t, 768)
        # any pointer in here that lands on a db::CLUB?
        for k in range(0, len(blk) - 7, 8):
            v = int.from_bytes(blk[k:k + 8], "little")
            i = bisect.bisect_right(clubs, v) - 1
            if 0 <= i < len(clubs) and 0 <= v - clubs[i] < CSTRIDE:
                nm = chain(int.from_bytes(p.read(clubs[i] + CLUB_NAME, 8) or b"\0" * 8, "little"))
                print("      +%-4d -> db::CLUB 0x%x +%d   name=%r"
                      % (k, clubs[i], v - clubs[i], nm))
        # and any text directly reachable
        for k in range(0, len(blk) - 7, 8):
            tx = chain(int.from_bytes(blk[k:k + 8], "little"))
            if tx:
                print("      +%-4d text %r" % (k, tx))
        print()
