"""Job 52 - find the league, its clubs, and Manchester United.

db::TEAM +80 -> db::COMP. Saka is at Arsenal, so his team's comp is the English
top flight; every team sharing that comp is a Premier League club. Squads come
free: we already read all 124k players, so group them by their +304 team pointer.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import collections, os
import memkit as mk

PVT_RVA = 0x4509828
PSTRIDE, ID_OFF, TEAM_PTR, CA_OFF = 968, 660, 304, 612
TEAM_CLUB, TEAM_COMP = 48, 80
CLUB_NAME = 256
ANCHOR = {28122642: "Saka", 29179241: "Haaland", 2002131583: "Mills"}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]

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
    rows = []
    anchors = {}
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for i in mk.find_needle(d, needle, align=8):
                a = a0 + i
                rec = p.read_safe(a, PSTRIDE)
                uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
                tm = int.from_bytes(rec[TEAM_PTR:TEAM_PTR + 8], "little")
                ca = int.from_bytes(rec[CA_OFF:CA_OFF + 2], "little")
                rows.append((uid, tm, ca))
                if uid in ANCHOR:
                    anchors[uid] = tm
            off += n
    print("players %d, teams referenced %d\n" % (len(rows), len({t for _, t, _ in rows if t})))

    tvt = int.from_bytes(p.read(anchors[28122642], 8), "little")
    print("db::TEAM vtable 0x%x  (RVA 0x%x)\n" % (tvt, tvt - base))

    def team_info(t):
        club = int.from_bytes(p.read(t + TEAM_CLUB, 8) or b"\0" * 8, "little")
        comp = int.from_bytes(p.read(t + TEAM_COMP, 8) or b"\0" * 8, "little")
        nm = chain(int.from_bytes(p.read(club + CLUB_NAME, 8) or b"\0" * 8, "little")) if club else None
        return club, comp, nm

    for uid, label in ANCHOR.items():
        t = anchors.get(uid)
        if t:
            c, comp, nm = team_info(t)
            print("%-9s team 0x%x  club %r  comp 0x%x" % (label, t, nm, comp))

    target_comp = team_info(anchors[28122642])[1]
    squads = collections.defaultdict(list)
    for uid, tm, ca in rows:
        if tm:
            squads[tm].append((ca, uid))

    print("\n=== every team in Arsenal's competition (0x%x) ===" % target_comp)
    league = []
    for t, members in squads.items():
        c, comp, nm = team_info(t)
        if comp == target_comp:
            cas = sorted((x for x, _ in members if x > 0), reverse=True)
            top11 = cas[:11]
            league.append((sum(top11) / len(top11) if top11 else 0, nm, t, len(members)))
    league.sort(reverse=True)
    print("%-9s %-8s %6s %6s   %s" % ("club", "squad", "top11CA", "", "team addr"))
    for avg, nm, t, n in league:
        print("  %-10r squad %3d   top-11 avg CA %5.1f   team 0x%x" % (nm, n, avg, t))
    mk.jdump({"comp": "0x%x" % target_comp,
              "teams": [{"name": nm, "team": "0x%x" % t, "squad": n, "top11": avg}
                        for avg, nm, t, n in league]},
             os.path.join(mk.RESULTS, "52_league.json"))
