"""Job 74 - find the manager called "Rose Bot" and the club he runs.

db::HUMAN_NON_PLAYER is the human-manager class. Non-player records lay out
differently from players, so sweep every pointer offset for the same 2-hop name
chain the players use, and for pointers into db::TEAM.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import collections, json, os
import memkit as mk
import fm26

PVT_RVA, CLUB_VT_RVA = 0x4509828, 0x44BA518
TARGETS = ["db::HUMAN_NON_PLAYER", "GAME_HUMAN_NON_PLAYER"]
SPAN = 1400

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
    smod = lambda nd, al=1: [b + i for b, d in blobs for i in mk.find_needle(d, nd, align=al)]
    def mread(a, n):
        for b, d in blobs:
            if b <= a and a + n <= b + len(d):
                return d[a - b:a - b + n]
        return p.read(a, n)

    vts = []
    for addr, mang in names.items():
        if demangle(mang) in TARGETS:
            rva = (base + (addr - old_base) - 16) - base
            for c12 in smod(rva.to_bytes(4, "little"), 4):
                col = c12 - 12
                h = mread(col, 24)
                if len(h) >= 24 and int.from_bytes(h[0:4], "little") in (0, 1) \
                        and int.from_bytes(h[12:16], "little") == rva:
                    for hol in smod(col.to_bytes(8, "little"), 8):
                        vts.append(hol + 8)
    vts = sorted(set(vts))
    print("human-manager vtables: %s\n" % ["0x%x" % v for v in vts])

    need = {(base + PVT_RVA).to_bytes(8, "little"): "player"}
    for v in vts:
        need[v.to_bytes(8, "little")] = "human"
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
    humans = sorted(set(hits["human"]))
    print("human non-player instances: %d" % len(humans))

    rd = lambda a, n: p.read(a, n)
    teams = sorted({int.from_bytes(p.read(a + fm26.OFF_TEAM_PTR, 8) or b"\0" * 8, "little")
                    for a in hits["player"]})
    tset = {t for t in teams if 0x10000000000 < t < 0x7FF000000000}

    def clubname(team):
        cl = int.from_bytes(p.read(team + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little")
        if not (0x10000000000 < cl < 0x7FF000000000):
            return None
        return fm26.read_name(rd, cl + fm26.OFF_CL_NAME)

    print("\n=== each human manager: name fields and club ===")
    name_offsets = collections.Counter()
    for a in humans:
        found_names, found_clubs = [], []
        for o in range(0, SPAN - 7, 8):
            t = fm26.read_name(rd, a + o)
            if t and 1 < len(t) < 40:
                found_names.append((o, t))
                name_offsets[o] += 1
            v = int.from_bytes(p.read(a + o, 8) or b"\0" * 8, "little")
            if v in tset:
                c = clubname(v)
                if c:
                    found_clubs.append((o, c))
        print("\n  instance 0x%x" % a)
        print("     names : %s" % (found_names[:8] or "none"))
        print("     clubs : %s" % (found_clubs[:4] or "none"))

    print("\n=== offsets that hold a name across the human managers ===")
    for o, c in name_offsets.most_common(10):
        print("   +%-4d in %d/%d" % (o, c, len(humans)))
