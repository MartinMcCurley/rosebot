"""Job b4 - find the club's money, and check the reputation fields.

Ground truth from Celtic's Recruitment Budgets screen, this save:
    transfer budget   current 5,000,000   original 5,000,000   spent 0
    wage budget       25,000 p/w available, 658,000 p/w currently spent
    scouting budget   390,000 available, 0 spent, world range 360,000 (30,000 p/m)

Celtic's db::CLUB is reached from any Celtic player: +304 db::TEAM, +48
db::CLUB. db::CLUB +336 is already known to point at db::CLUB_FINANCE. This
job dumps both objects and reports every offset holding one of those
figures, as u32, u64 and a few common scalings.

It also prints the three candidate reputation fields (+606/+608/+610) for
known players, because sorting 31k players on +610 in job b2 returned
Slovenian lower-league players, so at least one of those is not reputation.
"""

import os
import sys
import time

import memkit as mk

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

VT_RVA = 0x4509828
STRIDE = 968
OFF_ATTR, LEN_ATTR = 351, 54
OFF_CA = 612
OFF_REP_HOME, OFF_REP_CUR, OFF_REP_WORLD = 606, 608, 610
OFF_FIRST, OFF_LAST, OFF_COMMON = 728, 736, 744
OFF_TEAM, OFF_T_CLUB, OFF_T_COMP = 304, 48, 80
OFF_CL_NAME, OFF_CL_FINANCE, OFF_CL_NATION = 256, 336, 216
CLUB_SIZE = 368
PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000

WANT = {
    5000000: "transfer budget (current and original)",
    25000: "wage budget available p/w",
    390000: "scouting budget available",
    360000: "scouting world range",
    30000: "scouting world range p/m",
}
# wage spend is quoted rounded to 658K, so look for anything close
WAGE_SPEND = (650000, 666000)


def read_name(p, address):
    a = int.from_bytes(p.read(address, 8) or b"", "little")
    if not (PTR_LO < a < PTR_HI):
        return None
    b = int.from_bytes(p.read(a, 8) or b"\0" * 8, "little")
    if not (PTR_LO < b < PTR_HI):
        return None
    head = p.read(b, 4)
    if len(head) < 4:
        return None
    n = int.from_bytes(head, "little")
    if not (0 < n <= 60):
        return None
    raw = p.read(b + 4, n)
    if len(raw) < n:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def scan(data, base_label):
    """Report every offset whose u32 or u64 matches a wanted figure."""
    hits = []
    for off in range(0, len(data) - 8):
        for width in (4, 8):
            if off + width > len(data):
                continue
            v = int.from_bytes(data[off:off + width], "little")
            if v in WANT:
                hits.append((off, width, v, WANT[v]))
            elif WAGE_SPEND[0] <= v <= WAGE_SPEND[1]:
                hits.append((off, width, v, "~wage spend p/w"))
    seen = set()
    for off, width, v, lab in hits:
        key = (off, v)
        if key in seen:
            continue
        seen.add(key)
        print("  %s +%-5d u%-2d = %-12d  %s" % (base_label, off, width * 8, v, lab))
    return hits


pid, exe = mk.find_fm()
t0 = time.time()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + VT_RVA).to_bytes(8, "little")
    recs = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            take = min(n + STRIDE, r["size"] - off)
            d = p.read(r["base"] + off, take)
            if len(d) < take:
                d = p.read_safe(r["base"] + off, take)
            for i in mk.find_needle(d, needle, align=8):
                if i < n and i + STRIDE <= len(d):
                    rec = d[i:i + STRIDE]
                    if sum(rec[OFF_ATTR:OFF_ATTR + LEN_ATTR]) >= 250:
                        recs.append((r["base"] + off + i, rec))
            off += n
    print("%d players, %.1fs" % (len(recs), time.time() - t0))

    # --------------------------------------------------- find Celtic's club
    club_addr = None
    team_addr = None
    for a, rec in recs:
        t = int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI):
            continue
        c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
        if not (PTR_LO < c < PTR_HI):
            continue
        if read_name(p, c + OFF_CL_NAME) == "Celtic":
            club_addr, team_addr = c, t
            break
    if not club_addr:
        raise SystemExit("Celtic not found")
    print("Celtic db::TEAM 0x%x  db::CLUB 0x%x" % (team_addr, club_addr))

    club = p.read_safe(club_addr, CLUB_SIZE)
    print("\n=== db::CLUB, %d bytes ===" % len(club))
    print(mk.hexdump(club, club_addr))
    print("\nmoney figures inside db::CLUB:")
    scan(club, "CLUB")

    fin = int.from_bytes(club[OFF_CL_FINANCE:OFF_CL_FINANCE + 8], "little")
    print("\ndb::CLUB +%d -> db::CLUB_FINANCE 0x%x" % (OFF_CL_FINANCE, fin))
    if PTR_LO < fin < PTR_HI:
        blob = p.read_safe(fin, 4096)
        print("\n=== db::CLUB_FINANCE, first 1024 bytes ===")
        print(mk.hexdump(blob[:1024], fin))
        print("\nmoney figures inside db::CLUB_FINANCE (4096 bytes searched):")
        scan(blob, "FIN")

    # Also sweep every pointer hanging off db::CLUB, one level down, in case
    # the budgets live in a sibling object rather than CLUB_FINANCE.
    print("\n=== one level down from every pointer in db::CLUB ===")
    for off in range(0, CLUB_SIZE - 8, 8):
        ptr = int.from_bytes(club[off:off + 8], "little")
        if not (PTR_LO < ptr < PTR_HI):
            continue
        blob = p.read_safe(ptr, 1024)
        if not blob:
            continue
        hits = []
        for o2 in range(0, len(blob) - 8):
            for width in (4, 8):
                v = int.from_bytes(blob[o2:o2 + width], "little")
                if v in WANT or WAGE_SPEND[0] <= v <= WAGE_SPEND[1]:
                    hits.append((o2, width, v))
        if hits:
            print("  CLUB+%-4d -> 0x%x" % (off, ptr))
            seen = set()
            for o2, width, v in hits:
                if (o2, v) in seen:
                    continue
                seen.add((o2, v))
                print("        +%-5d u%-2d = %d" % (o2, width * 8, v))

    # ----------------------------------------------------- reputation check
    print("\n=== reputation candidates for known players ===")
    print("%-26s %5s %6s %6s %6s" % ("name", "CA", "+606", "+608", "+610"))
    top = sorted(recs, key=lambda ar: -int.from_bytes(ar[1][OFF_CA:OFF_CA + 2], "little"))[:12]
    celtic = [(a, rec) for a, rec in recs
              if int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little") == team_addr]
    celtic.sort(key=lambda ar: -int.from_bytes(ar[1][OFF_CA:OFF_CA + 2], "little"))
    for a, rec in top + celtic[:10]:
        nm = read_name(p, a + OFF_COMMON) or (
            "%s %s" % (read_name(p, a + OFF_FIRST) or "",
                       read_name(p, a + OFF_LAST) or "")).strip()
        print("%-26s %5d %6d %6d %6d"
              % (nm[:26], int.from_bytes(rec[OFF_CA:OFF_CA + 2], "little"),
                 int.from_bytes(rec[OFF_REP_HOME:OFF_REP_HOME + 2], "little"),
                 int.from_bytes(rec[OFF_REP_CUR:OFF_REP_CUR + 2], "little"),
                 int.from_bytes(rec[OFF_REP_WORLD:OFF_REP_WORLD + 2], "little")))

    mk.jdump({"club": "0x%x" % club_addr, "finance": "0x%x" % fin,
              "club_hex": club.hex()},
             os.path.join(mk.RESULTS, "b4_money.json"))
    print("\ndone in %.1fs" % (time.time() - t0))
