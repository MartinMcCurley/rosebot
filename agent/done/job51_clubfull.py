"""Job 51 - full club names, and find Manchester United."""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import bisect, collections, os
import memkit as mk

PVT_RVA, CLUB_VT_RVA = 0x4509828, 0x44BA518
PSTRIDE, ID_OFF, TEAM_PTR = 968, 660, 304
CSTRIDE, TEAM_CLUB = 368, 48
RANGERS_UID = 2002131583

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]

    def classname(vt):
        col = int.from_bytes(p.read(vt - 8, 8) or b"\0" * 8, "little")
        if not (base <= col < base + size):
            return None
        h = p.read(col, 24)
        if len(h) < 24:
            return None
        td = base + int.from_bytes(h[12:16], "little")
        nm = (p.read(td + 16, 128) or b"").split(b"\x00")[0].decode("ascii", "replace")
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

    clubs, mills = [], None
    cn = (base + CLUB_VT_RVA).to_bytes(8, "little")
    pn = (base + PVT_RVA).to_bytes(8, "little")
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for i in mk.find_needle(d, cn, align=8):
                clubs.append(a0 + i)
            for i in mk.find_needle(d, pn, align=8):
                a = a0 + i
                if int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little") == RANGERS_UID:
                    mills = a
            off += n
    clubs.sort()

    team = int.from_bytes(p.read(mills + TEAM_PTR, 8), "little")
    club = int.from_bytes(p.read(team + TEAM_CLUB, 8), "little")
    print("Mills 0x%x -> team 0x%x -> club 0x%x\n" % (mills, team, club))

    for label, addr, span in (("db::TEAM", team, 184), ("db::CLUB", club, CSTRIDE)):
        print("=== %s at 0x%x ===" % (label, addr))
        blk = p.read_safe(addr, span)
        for k in range(0, span - 7, 8):
            v = int.from_bytes(blk[k:k + 8], "little")
            if not (0x10000000000 < v < 0x7FF000000000):
                continue
            t = chain(v)
            vt = int.from_bytes(p.read(v, 8) or b"\0" * 8, "little")
            cls = classname(vt) if base <= vt < base + size else None
            bits = []
            if t:
                bits.append("text=%r" % t)
            if cls:
                bits.append("class=%s" % cls)
            if bits:
                print("   +%-4d 0x%x  %s" % (k, v, "  ".join(bits)))
        print()

    print("=== a sample of club names, to see the naming convention ===")
    i = bisect.bisect_left(clubs, club)
    for ca in clubs[max(0, i - 2): i + 22]:
        nm = chain(int.from_bytes(p.read(ca + 256, 8) or b"\0" * 8, "little"))
        print("   0x%x %r" % (ca, nm))

    print("\n=== clubs whose name looks like Manchester United ===")
    for ca in clubs:
        nm = chain(int.from_bytes(p.read(ca + 256, 8) or b"\0" * 8, "little"))
        if nm and nm.upper() in ("MUFC", "MUN", "MU", "MAN UTD", "MAN U") or (nm and "utd" in nm.lower()):
            print("   0x%x %r" % (ca, nm))
