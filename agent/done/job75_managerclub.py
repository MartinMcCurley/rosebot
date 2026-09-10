"""Job 75 - which club does Rose Bot manage?

The manager record holds no club pointer in its first 1400 bytes, so look the
other way: find what points AT him. A club or team holding a manager pointer is
the link.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import bisect, collections, json, os
import memkit as mk
import fm26

PVT_RVA, CLUB_VT_RVA = 0x4509828, 0x44BA518
TEAM_VT_RVA = 0x44c13a8
MANAGERS = {0x2b7e4e4c720: "Rose Bot", 0x2b7e4e4c190: "Martin McCurley"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base = gp["base"]
    rd = lambda a, n: p.read(a, n)

    # confirm the manager addresses still hold the right names
    live = {}
    for a, nm in MANAGERS.items():
        f = fm26.read_name(rd, a + 80)
        l = fm26.read_name(rd, a + 88)
        got = " ".join(x for x in (f, l) if x)
        print("0x%x -> %r (expected %r)" % (a, got, nm))
        if got:
            live[a] = got
    if not live:
        raise SystemExit("manager addresses stale - re-run job74")

    need = {(base + PVT_RVA).to_bytes(8, "little"): "player",
            (base + CLUB_VT_RVA).to_bytes(8, "little"): "club",
            (base + TEAM_VT_RVA).to_bytes(8, "little"): "team"}
    for a in live:
        for delta in (0, 40):
            need[(a + delta).to_bytes(8, "little")] = "MGR:0x%x+%d" % (a, delta)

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
    print("\nclubs %d  teams %d  players %d" % (len(clubs), len(teams), len(hits["player"])))

    def clubname(cl):
        return fm26.read_name(rd, cl + fm26.OFF_CL_NAME)

    def owner(v, arr, span):
        i = bisect.bisect_right(arr, v) - 1
        return (arr[i], v - arr[i]) if 0 <= i < len(arr) and 0 <= v - arr[i] < span else (None, None)

    print("\n=== who points at each manager? ===")
    for lab, locs in sorted(hits.items()):
        if not lab.startswith("MGR:"):
            continue
        addr = int(lab.split(":")[1].split("+")[0], 16)
        print("\n  %s (%s): %d reference(s)" % (lab, live.get(addr, "?"), len(locs)))
        for L in locs[:14]:
            t, to = owner(L, teams, 184)
            c, co = owner(L, clubs, fm26.CLUB_SIZE)
            if t is not None:
                print("     0x%x -> db::TEAM 0x%x +%d   club %r" % (L, t, to, clubname(
                    int.from_bytes(p.read(t + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little"))))
            elif c is not None:
                print("     0x%x -> db::CLUB 0x%x +%d   club %r" % (L, c, co, clubname(c)))
            else:
                print("     0x%x -> (not a club or team)" % L)
