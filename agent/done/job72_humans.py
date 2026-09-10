"""Job 72 - which clubs are run by human managers?

RTTI lists db::HUMAN_NON_PLAYER. Enumerate its instances and follow them to a
team, and we know which clubs are played by people rather than the AI.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import bisect, collections, json, os
import memkit as mk
import fm26

PVT_RVA = 0x4509828
TARGETS = ["db::HUMAN_NON_PLAYER", "db::ACTUAL_NON_PLAYER", "GAME_HUMAN_NON_PLAYER"]

def demangle(nm):
    s = nm[4:].rstrip("@")
    p = [x for x in s.split("@") if x]
    return "::".join(reversed(p)) if p else nm

pid, exe = mk.find_fm()
rtti = json.load(open(os.path.join(mk.RESULTS, "03_rtti.json"), encoding="utf-8"))
old_base = int(rtti["module_base"])
names = {int(a, 16): v for a, v in rtti["names"].items()}

with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]
    img = [r for r in p.regions(types=(mk.MEM_IMAGE,)) if base <= r["base"] < base + size]
    blobs = [(r["base"], p.read_safe(r["base"], r["size"])) for r in img]

    def smod(nd, align=1):
        out = []
        for b, data in blobs:
            for i in mk.find_needle(data, nd, align=align):
                out.append(b + i)
        return out

    def mread(a, n):
        for b, data in blobs:
            if b <= a and a + n <= b + len(data):
                return data[a - b: a - b + n]
        return p.read(a, n)

    want = {}
    for addr, mang in names.items():
        d = demangle(mang)
        if d in TARGETS:
            want.setdefault(d, []).append(base + (addr - old_base))
    vts = {}
    for nm, tds in want.items():
        found = []
        for tdn in tds:
            rva = (tdn - 16) - base
            for c12 in smod(rva.to_bytes(4, "little"), align=4):
                col = c12 - 12
                h = mread(col, 24)
                if len(h) < 24 or int.from_bytes(h[0:4], "little") not in (0, 1):
                    continue
                if int.from_bytes(h[12:16], "little") != rva:
                    continue
                for hol in smod(col.to_bytes(8, "little"), align=8):
                    found.append(hol + 8)
        vts[nm] = sorted(set(found))
        print("%-28s %d vtable(s)" % (nm, len(vts[nm])))

    need = {(base + PVT_RVA).to_bytes(8, "little"): "player"}
    for nm, vs in vts.items():
        for v in vs:
            need[v.to_bytes(8, "little")] = nm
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
    print()
    for nm in TARGETS:
        print("%-28s %d instances" % (nm, len(hits.get(nm, []))))

    rd = lambda a, n: p.read(a, n)
    def clubname(team):
        club = int.from_bytes(p.read(team + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little")
        if not (0x10000000000 < club < 0x7FF000000000):
            return None
        return fm26.read_name(rd, club + fm26.OFF_CL_NAME)

    # teams referenced by players, so we can tell a team pointer when we see one
    teams = sorted({int.from_bytes(p.read(a + fm26.OFF_TEAM_PTR, 8) or b"\0" * 8, "little")
                    for a in hits["player"]})
    teams = [t for t in teams if 0x10000000000 < t < 0x7FF000000000]
    tset = set(teams)

    for nm in TARGETS:
        inst = hits.get(nm, [])
        if not inst:
            continue
        print("\n=== %s: who and where ===" % nm)
        for a in inst[:40]:
            first = fm26.read_name(rd, a + fm26.OFF_FIRST_NAME)
            last = fm26.read_name(rd, a + fm26.OFF_LAST_NAME)
            who = " ".join(x for x in (first, last) if x) or "?"
            blk = p.read_safe(a, 1200)
            clubs = []
            for o in range(0, len(blk) - 7, 8):
                v = int.from_bytes(blk[o:o + 8], "little")
                if v in tset:
                    c = clubname(v)
                    if c:
                        clubs.append((o, c))
            print("   %-28s %s" % (who[:28], clubs[:4] if clubs else "no team pointer found"))
