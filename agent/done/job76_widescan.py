"""Job 76 - scan the manager records wide for a club or team pointer."""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import bisect, collections
import memkit as mk
import fm26

PVT_RVA, CLUB_VT_RVA, TEAM_VT_RVA = 0x4509828, 0x44BA518, 0x44c13a8
MGRS = {0x2b7e4e4c720: "Rose Bot", 0x2b7e4e4c190: "Martin McCurley"}
SPAN = 12288

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]
    rd = lambda a, n: p.read(a, n)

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

    need = {(base + CLUB_VT_RVA).to_bytes(8, "little"): "club",
            (base + TEAM_VT_RVA).to_bytes(8, "little"): "team"}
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
    clubs, teams = sorted(hits["club"]), sorted(hits["team"])
    print("clubs %d teams %d\n" % (len(clubs), len(teams)))

    def own(v, arr, span):
        i = bisect.bisect_right(arr, v) - 1
        return (arr[i], v - arr[i]) if 0 <= i < len(arr) and 0 <= v - arr[i] < span else (None, None)

    cn = lambda cl: fm26.read_name(rd, cl + fm26.OFF_CL_NAME)

    for a, nm in MGRS.items():
        print("=== %s @ 0x%x, first %d bytes ===" % (nm, a, SPAN))
        blk = p.read_safe(a, SPAN)
        shown = 0
        for o in range(0, SPAN - 7, 8):
            v = int.from_bytes(blk[o:o + 8], "little")
            if not (0x10000000000 < v < 0x7FF000000000):
                continue
            t, to = own(v, teams, 184)
            c, co = own(v, clubs, fm26.CLUB_SIZE)
            if t is not None:
                club = int.from_bytes(p.read(t + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little")
                print("   +%-5d -> db::TEAM 0x%x +%d   club %r" % (o, t, to, cn(club)))
                shown += 1
            elif c is not None:
                print("   +%-5d -> db::CLUB 0x%x +%d   club %r" % (o, c, co, cn(c)))
                shown += 1
            if shown >= 12:
                break
        if not shown:
            print("   no club or team pointer anywhere in %d bytes" % SPAN)
            print("   classes of the first 20 pointers, for orientation:")
            k = 0
            for o in range(0, SPAN - 7, 8):
                v = int.from_bytes(blk[o:o + 8], "little")
                if not (0x10000000000 < v < 0x7FF000000000):
                    continue
                vt = int.from_bytes(p.read(v, 8) or b"\0" * 8, "little")
                cls = classname(vt) if base <= vt < base + size else None
                if cls:
                    print("      +%-5d -> %s" % (o, cls))
                    k += 1
                    if k >= 20:
                        break
        print()
