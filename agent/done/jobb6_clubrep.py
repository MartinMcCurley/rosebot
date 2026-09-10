"""Job b6 - find club reputation, the missing half of the signability gate.

No u16 in db::CLUB's 368 bytes ranks Real Madrid above Celtic above Turriff
United, so reputation is not stored there. Look in db::TEAM, in db::CLUB as
u32, and one level down through every pointer in both.

The test is a group test rather than a strict ordering: every one of the six
elite clubs must come out above Celtic, and Celtic above all three Highland
League clubs. That tolerates the elite six being jumbled among themselves,
which they will be.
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
OFF_TEAM, OFF_T_CLUB = 304, 48
OFF_CL_NAME = 256
CLUB_SIZE, TEAM_SIZE = 368, 184
PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000

BIG = ["RM", "FCB", "PSG", "MCI", "ARS", "LIV"]
MID = ["Celtic"]
SMALL = ["Turra", "Gretna", "Huntly"]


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


def report(label, blobs, width, size):
    """blobs: name -> bytes. Print offsets passing the group test."""
    hits = 0
    step = 2 if width == 2 else 4
    for off in range(0, size - width, step):
        vals = {}
        ok = True
        for nm, b in blobs.items():
            if off + width > len(b):
                ok = False
                break
            vals[nm] = int.from_bytes(b[off:off + width], "little")
        if not ok:
            continue
        if any(not (0 < v <= 20000) for v in vals.values()):
            continue
        big = [vals[n] for n in BIG if n in vals]
        mid = [vals[n] for n in MID if n in vals]
        small = [vals[n] for n in SMALL if n in vals]
        if not big or not mid or not small:
            continue
        if min(big) > max(mid) > max(small):
            print("  %s +%-4d u%d  %s" % (label, off, width * 8,
                  "  ".join("%s=%d" % (n, vals[n]) for n in
                            BIG + MID + SMALL if n in vals)))
            hits += 1
    if not hits:
        print("  %s: nothing passed" % label)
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

    want = set(BIG + MID + SMALL)
    club_of = {}
    team_of = {}
    for a, rec in recs:
        t = int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI) or t in team_of.values():
            if not (PTR_LO < t < PTR_HI):
                continue
        c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
        if not (PTR_LO < c < PTR_HI):
            continue
        nm = read_name(p, c + OFF_CL_NAME)
        if nm in want and nm not in club_of:
            club_of[nm] = c
            team_of[nm] = t
        if len(club_of) == len(want):
            break
    print("resolved clubs: %s" % sorted(club_of))
    missing = want - set(club_of)
    if missing:
        print("  missing: %s" % sorted(missing))

    clubs = {n: p.read_safe(a, CLUB_SIZE) for n, a in club_of.items()}
    teams = {n: p.read_safe(a, TEAM_SIZE) for n, a in team_of.items()}

    print("\n=== db::CLUB ===")
    report("CLUB", clubs, 2, CLUB_SIZE)
    report("CLUB", clubs, 4, CLUB_SIZE)
    print("\n=== db::TEAM ===")
    report("TEAM", teams, 2, TEAM_SIZE)
    report("TEAM", teams, 4, TEAM_SIZE)

    print("\n=== one level down from db::CLUB pointers ===")
    for off in range(0, CLUB_SIZE - 8, 8):
        blobs = {}
        for n, b in clubs.items():
            ptr = int.from_bytes(b[off:off + 8], "little")
            if not (PTR_LO < ptr < PTR_HI):
                blobs = {}
                break
            blobs[n] = p.read_safe(ptr, 512)
        if len(blobs) == len(clubs):
            report("CLUB+%d ->" % off, blobs, 2, 512)
            report("CLUB+%d ->" % off, blobs, 4, 512)

    print("\n=== one level down from db::TEAM pointers ===")
    for off in range(0, TEAM_SIZE - 8, 8):
        blobs = {}
        for n, b in teams.items():
            ptr = int.from_bytes(b[off:off + 8], "little")
            if not (PTR_LO < ptr < PTR_HI):
                blobs = {}
                break
            blobs[n] = p.read_safe(ptr, 512)
        if len(blobs) == len(teams):
            report("TEAM+%d ->" % off, blobs, 2, 512)
            report("TEAM+%d ->" % off, blobs, 4, 512)

    print("\ndone in %.1fs" % (time.time() - t0))
