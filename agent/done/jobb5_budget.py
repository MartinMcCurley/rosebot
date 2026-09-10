"""Job b5 - pin down the budget block, and find club reputation.

b4 found 5,000,000 at db::CLUB_FINANCE +1996, +2000 and +2012, and the
weekly wage bill (658,208, screen says 658K) at +2076. This job prints that
whole region as a labelled u32 table so the three copies can be told apart,
and hunts the wage budget: the screen says 25,000 p/w still available, which
is a derived figure, so the stored number is probably the ceiling
658,208 + 25,000 = 683,208.

It also finds club reputation, which the signability gate needs. Rather
than guess a value, it reads the same u16 offset across clubs of very
different size and keeps the offsets that rank them correctly.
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
OFF_REP_CUR = 608
OFF_TEAM, OFF_T_CLUB = 304, 48
OFF_CL_NAME, OFF_CL_FINANCE = 256, 336
CLUB_SIZE = 368
PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000

TARGETS = {5000000, 683208, 658208, 25000, 390000, 360000, 30000, 683000}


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

    # ------------------------------------------------- every club in the save
    clubs = {}          # club address -> (short name, best CA at the club)
    for a, rec in recs:
        t = int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI):
            continue
        c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
        if not (PTR_LO < c < PTR_HI):
            continue
        ca = int.from_bytes(rec[OFF_CA:OFF_CA + 2], "little")
        rep = int.from_bytes(rec[OFF_REP_CUR:OFF_REP_CUR + 2], "little")
        if c not in clubs:
            clubs[c] = [None, 0, 0, 0]
        e = clubs[c]
        e[1] = max(e[1], ca)
        e[2] += rep if rep <= 10000 else 0
        e[3] += 1
    print("%d distinct clubs" % len(clubs))
    for c in clubs:
        clubs[c][0] = read_name(p, c + OFF_CL_NAME)

    celtic = next((c for c, e in clubs.items() if e[0] == "Celtic"), None)
    if not celtic:
        raise SystemExit("Celtic not found")

    # ---------------------------------------------------------- the budgets
    fin = int.from_bytes(p.read(celtic + OFF_CL_FINANCE, 8) or b"\0" * 8, "little")
    blob = p.read_safe(fin, 8192)
    print("\n=== db::CLUB_FINANCE +1900..2200 as u32 ===")
    for off in range(1900, 2204, 4):
        v = int.from_bytes(blob[off:off + 4], "little")
        sv = int.from_bytes(blob[off:off + 4], "little", signed=True)
        mark = "  <<<" if v in TARGETS else ""
        print("  +%-5d  %-14d  (signed %-14d)%s" % (off, v, sv, mark))

    print("\n=== every wanted figure anywhere in the first 8192 bytes ===")
    seen = set()
    for off in range(0, len(blob) - 8):
        for width in (4, 8):
            v = int.from_bytes(blob[off:off + width], "little")
            if v in TARGETS and (off, v) not in seen:
                seen.add((off, v))
                print("  +%-5d u%-2d = %d" % (off, width * 8, v))

    # -------------------------------------------------- club reputation hunt
    # Rank a handful of clubs by the best player at each, then keep every u16
    # offset in db::CLUB whose ordering agrees.
    ranked = sorted(clubs.items(), key=lambda ce: -ce[1][1])
    picks = []
    for c, e in ranked:
        if e[0] and e[3] >= 8:
            picks.append((c, e))
        if len(picks) >= 6:
            break
    weak = [ce for ce in sorted(clubs.items(), key=lambda ce: ce[1][1])
            if ce[1][0] and ce[1][3] >= 8][:3]
    picks += weak
    if celtic not in [c for c, _ in picks]:
        picks.append((celtic, clubs[celtic]))

    print("\n=== clubs sampled (by best player at the club) ===")
    data = {}
    for c, e in picks:
        data[c] = p.read_safe(c, CLUB_SIZE)
        print("  %-10s best CA %3d  squad %3d  mean player rep %5.0f"
              % (e[0], e[1], e[3], e[2] / max(1, e[3])))

    order = [c for c, e in sorted(picks, key=lambda ce: -ce[1][1])]
    print("\n=== u16 fields in db::CLUB that rank those clubs in the same order ===")
    good = []
    for off in range(0, CLUB_SIZE - 2, 2):
        vals = [int.from_bytes(data[c][off:off + 2], "little") for c in order]
        if any(v == 0 or v > 10000 for v in vals):
            continue
        if len(set(vals)) < len(vals) - 1:
            continue
        if all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1)):
            good.append((off, vals))
    for off, vals in good:
        print("  +%-4d  %s" % (off, "  ".join(
            "%s=%d" % (clubs[c][0], v) for c, v in zip(order, vals))))
    if not good:
        print("  none strictly ordered - printing every plausible u16 instead")
        for off in range(0, CLUB_SIZE - 2, 2):
            vals = [int.from_bytes(data[c][off:off + 2], "little") for c in order]
            if all(0 < v <= 10000 for v in vals) and len(set(vals)) >= len(vals) - 1:
                print("  +%-4d  %s" % (off, "  ".join(
                    "%s=%d" % (clubs[c][0], v) for c, v in zip(order, vals))))

    mk.jdump({"celtic_club": "0x%x" % celtic, "finance": "0x%x" % fin},
             os.path.join(mk.RESULTS, "b5_budget.json"))
    print("\ndone in %.1fs" % (time.time() - t0))
