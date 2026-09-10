"""Job b3 - the eight person columns for players whose names mean something.

Job b2's shortlist was picked by world reputation at +610 and came back as
eighteen Slovenian lower-league players with 10s across the board, so that
field is not reputation, or not reputation for these records. Current
ability is trustworthy, so select on that instead.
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
OFF_CA, OFF_PA = 612, 614
OFF_UID = 660
OFF_FIRST, OFF_LAST, OFF_COMMON = 728, 736, 744
OFF_TEAM, OFF_T_CLUB, OFF_CL_NAME = 304, 48, 256
CAND, CAND_LEN = 760, 8
PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000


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


def disp(raw):
    return max(1, int(raw / 5 + 0.5))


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
    print("%d players with attributes, %.1fs" % (len(recs), time.time() - t0))

    def ca(ar):
        return int.from_bytes(ar[1][OFF_CA:OFF_CA + 2], "little")

    def full_name(a):
        common = read_name(p, a + OFF_COMMON)
        if common:
            return common
        first = read_name(p, a + OFF_FIRST) or ""
        last = read_name(p, a + OFF_LAST) or ""
        return ("%s %s" % (first, last)).strip()

    top = sorted(recs, key=lambda ar: -ca(ar))[:45]
    print("\n=== the 45 highest-CA players in the save ===")
    print("%-26s %4s %4s | %s" % ("name", "CA", "PA",
                                  "  ".join("c%d" % k for k in range(CAND_LEN))))
    rows = []
    for a, rec in top:
        nm = full_name(a)
        vals = list(rec[CAND:CAND + CAND_LEN])
        print("%-26s %4d %4d | %s"
              % (nm[:26], ca((a, rec)),
                 int.from_bytes(rec[OFF_PA:OFF_PA + 2], "little"),
                 "  ".join("%2d" % v for v in vals)))
        rows.append({"name": nm, "ca": ca((a, rec)),
                     "uid": int.from_bytes(rec[OFF_UID:OFF_UID + 4], "little"),
                     "person": vals,
                     "determination": disp(rec[OFF_ATTR + 51]),
                     "dirtiness": disp(rec[OFF_ATTR + 41]),
                     "aggression": disp(rec[OFF_ATTR + 45])})

    print("\n=== Celtic ===")
    clubcache = {}

    def club_of(rec):
        t = int.from_bytes(rec[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI):
            return None
        if t not in clubcache:
            c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
            clubcache[t] = read_name(p, c + OFF_CL_NAME) if PTR_LO < c < PTR_HI else None
        return clubcache[t]

    celtic = [(a, rec) for a, rec in recs if club_of(rec) == "Celtic"]
    celtic.sort(key=lambda ar: -ca(ar))
    print("%-26s %4s %4s %4s %4s | %s"
          % ("name", "CA", "Det", "Dir", "Agg",
             "  ".join("c%d" % k for k in range(CAND_LEN))))
    for a, rec in celtic:
        nm = full_name(a)
        vals = list(rec[CAND:CAND + CAND_LEN])
        print("%-26s %4d %4d %4d %4d | %s"
              % (nm[:26], ca((a, rec)), disp(rec[OFF_ATTR + 51]),
                 disp(rec[OFF_ATTR + 41]), disp(rec[OFF_ATTR + 45]),
                 "  ".join("%2d" % v for v in vals)))
        rows.append({"name": nm, "ca": ca((a, rec)), "club": "Celtic",
                     "uid": int.from_bytes(rec[OFF_UID:OFF_UID + 4], "little"),
                     "person": vals,
                     "determination": disp(rec[OFF_ATTR + 51]),
                     "dirtiness": disp(rec[OFF_ATTR + 41]),
                     "aggression": disp(rec[OFF_ATTR + 45])})

    mk.jdump({"offset": CAND, "rows": rows},
             os.path.join(mk.RESULTS, "b3_famous.json"))
    print("\ndone in %.1fs" % (time.time() - t0))
