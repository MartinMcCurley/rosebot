"""Job b8 - last look for club reputation, then build the fallback.

Two levels of pointer-walking turned up nothing but heap noise, and the RTTI
name table has no reputation class - only filter rules and news items - so
reputation is a plain field, not its own object. Two possibilities left:
the 368-byte db::CLUB stride understates the record, or it is on db::TEAM
further out. Read both wider and probe again.

Either way, compute the fallback yardstick now: the median reputation of a
club's best eleven. That is arguably the better predictor anyway - it says
who plays there today rather than who the club used to be.
"""

import os
import statistics
import struct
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
OFF_CA, OFF_REP_CUR = 612, 608
OFF_TEAM, OFF_T_CLUB = 304, 48
OFF_CL_NAME = 256
PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000

BIG = ["RM", "FCB", "PSG", "MCI", "ARS", "LIV"]
MID = ["Celtic"]
SMALL = ["Turra", "Gretna", "Huntly"]
ALL = BIG + MID + SMALL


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


def probe(label, blobs, size):
    for kind, width, step in (("u8", 1, 1), ("u16", 2, 2), ("u32", 4, 4), ("f32", 4, 4)):
        for off in range(0, size - width, step):
            vals = {}
            for n, b in blobs.items():
                if off + width > len(b):
                    vals = {}
                    break
                chunk = b[off:off + width]
                if kind == "f32":
                    v = struct.unpack("<f", chunk)[0]
                    if v != v or abs(v) == float("inf"):
                        vals = {}
                        break
                else:
                    v = int.from_bytes(chunk, "little")
                vals[n] = v
            if len(vals) != len(blobs):
                continue
            if any(not (0 < v <= 20000) for v in vals.values()):
                continue
            big = [vals[n] for n in BIG]
            if min(big) > vals["Celtic"] > max(vals[n] for n in SMALL):
                # demand a real spread: elite clubs at least 5x the minnows
                if min(big) >= 5 * max(vals[n] for n in SMALL):
                    print("  %s +%-5d %-3s  %s" % (label, off, kind, "  ".join(
                        ("%s=%.0f" % (n, vals[n])) for n in ALL)))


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

    squads = {}
    club_of, team_of, name_of = {}, {}, {}
    for a, rec in recs:
        t = int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI):
            continue
        if t not in name_of:
            c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
            name_of[t] = (read_name(p, c + OFF_CL_NAME) if PTR_LO < c < PTR_HI else None, c)
        nm, c = name_of[t]
        if not nm:
            continue
        squads.setdefault(nm, []).append(
            (int.from_bytes(rec[OFF_CA:OFF_CA + 2], "little"),
             int.from_bytes(rec[OFF_REP_CUR:OFF_REP_CUR + 2], "little")))
        if nm in ALL:
            club_of[nm], team_of[nm] = c, t

    print("%d players, %d clubs, %.1fs" % (len(recs), len(squads), time.time() - t0))

    print("\n=== wider probe of db::CLUB (2048B) and db::TEAM (1024B) ===")
    probe("CLUB", {n: p.read_safe(a, 2048) for n, a in club_of.items()}, 2048)
    probe("TEAM", {n: p.read_safe(a, 1024) for n, a in team_of.items()}, 1024)
    print("  (nothing above means club reputation is not a plain field there)")

    print("\n=== fallback yardstick: reputation of the best eleven ===")
    print("%-10s %5s %7s %7s %7s" % ("club", "squad", "best XI", "top CA", "max rep"))
    out = {}
    for nm in ALL + ["Rangers", "Hearts", "Aberdeen", "Hibernian"]:
        s = squads.get(nm)
        if not s:
            continue
        s = sorted(s, key=lambda cr: -cr[0])
        xi = [rep for _ca, rep in s[:11] if 0 < rep <= 10000]
        if not xi:
            continue
        out[nm] = round(statistics.median(xi))
        print("%-10s %5d %7d %7d %7d"
              % (nm, len(s), out[nm], s[0][0], max(xi)))

    mk.jdump(out, os.path.join(mk.RESULTS, "b8_squadrep.json"))
    print("\ndone in %.1fs" % (time.time() - t0))
