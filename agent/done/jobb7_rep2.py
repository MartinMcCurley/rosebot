"""Job b7 - club reputation, wider net.

b6 found only competition reputation (db::TEAM +80 -> db::COMP +348: Premier
League and Ligue 1 1050, La Liga 1000, Scottish Premiership 950, Highland
League 900). Club reputation is not a u16 or u32 in the first 512 bytes of
db::CLUB, db::TEAM, or anything they point at.

Widen it: 4096 bytes per pointed-to object, two levels deep, and test float32
as well as u8/u16/u32, since a 0..10000 rating could be stored either way.
"""

import os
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
OFF_TEAM, OFF_T_CLUB = 304, 48
OFF_CL_NAME = 256
CLUB_SIZE, TEAM_SIZE = 368, 184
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
    found = 0
    kinds = (("u8", 1, 1), ("u16", 2, 2), ("u32", 4, 4), ("f32", 4, 4))
    for kind, width, step in kinds:
        for off in range(0, size - width, step):
            vals = {}
            for n, b in blobs.items():
                if off + width > len(b):
                    vals = {}
                    break
                chunk = b[off:off + width]
                if kind == "f32":
                    v = struct.unpack("<f", chunk)[0]
                    if v != v or v in (float("inf"), float("-inf")):
                        vals = {}
                        break
                else:
                    v = int.from_bytes(chunk, "little")
                vals[n] = v
            if len(vals) != len(blobs):
                continue
            if any(not (0 < v <= 200000) for v in vals.values()):
                continue
            big = [vals[n] for n in BIG if n in vals]
            mid = [vals[n] for n in MID if n in vals]
            small = [vals[n] for n in SMALL if n in vals]
            if not (big and mid and small):
                continue
            if min(big) > max(mid) > max(small):
                fmt = "%s=%.1f" if kind == "f32" else "%s=%d"
                print("  %s +%-5d %-3s  %s"
                      % (label, off, kind,
                         "  ".join(fmt % (n, vals[n]) for n in ALL if n in vals)))
                found += 1
                if found > 40:
                    print("  ... (capped)")
                    return found
    return found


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

    want = set(ALL)
    club_of, team_of = {}, {}
    for a, rec in recs:
        t = int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI):
            continue
        c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
        if not (PTR_LO < c < PTR_HI):
            continue
        nm = read_name(p, c + OFF_CL_NAME)
        if nm in want and nm not in club_of:
            club_of[nm], team_of[nm] = c, t
        if len(club_of) == len(want):
            break

    clubs = {n: p.read_safe(a, CLUB_SIZE) for n, a in club_of.items()}
    teams = {n: p.read_safe(a, TEAM_SIZE) for n, a in team_of.items()}
    print("clubs: %s" % sorted(club_of))

    print("\n=== db::CLUB / db::TEAM themselves (u8 and float included) ===")
    probe("CLUB", clubs, CLUB_SIZE)
    probe("TEAM", teams, TEAM_SIZE)

    def descend(label, parents, size, depth):
        for off in range(0, size - 8, 8):
            child = {}
            for n, b in parents.items():
                ptr = int.from_bytes(b[off:off + 8], "little")
                if not (PTR_LO < ptr < PTR_HI):
                    child = {}
                    break
                child[n] = (ptr, p.read_safe(ptr, 4096))
            if len(child) != len(parents):
                continue
            blobs = {n: v[1] for n, v in child.items()}
            probe("%s+%d ->" % (label, off), blobs, 4096)
            if depth > 1:
                descend("%s+%d" % (label, off), blobs, 512, depth - 1)

    print("\n=== two levels down from db::CLUB ===")
    descend("CLUB", clubs, CLUB_SIZE, 2)
    print("\n=== two levels down from db::TEAM ===")
    descend("TEAM", teams, TEAM_SIZE, 2)
    print("\ndone in %.1fs" % (time.time() - t0))
