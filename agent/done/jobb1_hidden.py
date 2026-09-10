"""Job b1 - find every hidden attribute the scanner is still missing.

The 54-byte block at +351 carries only 5 of FM's 13 hidden attributes
(Consistency, Dirtiness, Important Matches, Injury Proneness, Versatility).
The other 8 belong to the PERSON: Adaptability, Ambition, Controversy,
Loyalty, Pressure, Professionalism, Sportsmanship, Temperament.

They are not in a separate object. All three db::ACTUAL_PLAYER vtables sit
inside the same 968-byte record (offsets 0, 648, 688), so the person data is
inherited into it. Re-reading job15's five-player dump showed one clean run
of eight bytes, every value 1..20, at +760 - wedged between two pointers and
just before the date of birth at +784.

This job tests that candidate against every record in the save:
  1. per-offset census of all 968 bytes, so no other hidden column is missed
  2. distribution of each of the eight columns at +760
  3. named Celtic players with their eight values, for a Genie Scout check

Nothing here writes to the game.
"""

import collections
import json
import os
import time

import memkit as mk

VT_RVA = 0x4509828
STRIDE = 968

OFF_POSITIONS, LEN_POSITIONS = 336, 15
OFF_ATTR, LEN_ATTR = 351, 54
OFF_CA, OFF_PA = 612, 614
OFF_UID = 660
OFF_TEAM = 304
OFF_FIRST, OFF_LAST = 728, 736
OFF_DOB = 784
OFF_T_CLUB, OFF_CL_NAME = 48, 256

CAND = 760          # the eight-byte candidate block
CAND_LEN = 8

# Everything fm26.py already names, so the census can ignore it.
CLAIMED = set()
for _s, _n in [(0, 8), (304, 8), (336, 15), (351, 54), (558, 2), (564, 4),
               (606, 2), (608, 2), (610, 2), (612, 2), (614, 2), (648, 8),
               (660, 4), (664, 4), (688, 8), (728, 8), (736, 8), (744, 8),
               (784, 4), (816, 8), (912, 8), (932, 4)]:
    CLAIMED.update(range(_s, _s + _n))

WANT = {
    2002131583: "Alex Mills (DC/DM/MC)",
    2002133839: "Wouter Smit (GK)",
    2002181264: "Txomin Martinez (D RLC)",
    2000269944: "Flavio Ferreira (ST)",
    2000391880: "Gary Robinson (GK)",
}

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


pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))

t0 = time.time()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base = gp["base"]
    vt = base + VT_RVA
    print("game_plugin.dll at 0x%016x -> vtable 0x%016x" % (base, vt))

    needle = vt.to_bytes(8, "little")
    records = []          # (address, 968 bytes)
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
                    records.append((r["base"] + off + i, d[i:i + STRIDE]))
            off += n

    print("found %d player records in %.1fs" % (len(records), time.time() - t0))
    if not records:
        raise SystemExit("no records - has FM been patched, or is no save loaded?")

    # ---------------------------------------------------------- 1. census
    # Only players whose attributes are actually loaded tell us anything; the
    # rest are blank shells inside leagues the save did not select.
    loaded = [(a, d) for a, d in records
              if sum(d[OFF_ATTR:OFF_ATTR + LEN_ATTR]) >= 250]
    print("%d of them have attributes loaded" % len(loaded))

    sample = loaded[:40000]
    hist = [collections.Counter() for _ in range(STRIDE)]
    for _a, d in sample:
        for off in range(STRIDE):
            hist[off][d[off]] += 1

    print("\n=== unclaimed byte columns that behave like an attribute ===")
    print("(>=98%% of values in 1..20, at least 12 distinct values seen)")
    attrlike = []
    for off in range(STRIDE):
        if off in CLAIMED:
            continue
        h = hist[off]
        tot = sum(h.values())
        if not tot:
            continue
        in20 = sum(c for v, c in h.items() if 1 <= v <= 20)
        if in20 / tot >= 0.98 and len(h) >= 12:
            mean = sum(v * c for v, c in h.items()) / tot
            attrlike.append((off, mean, len(h), max(h)))
    for off, mean, nd, mx in attrlike:
        print("  +%-4d mean %5.2f   %2d distinct   max %d" % (off, mean, nd, mx))
    print("  -> %d such columns" % len(attrlike))

    runs = []
    cur = []
    for off, mean, nd, mx in attrlike:
        if cur and off == cur[-1] + 1:
            cur.append(off)
        else:
            if cur:
                runs.append(cur)
            cur = [off]
    if cur:
        runs.append(cur)
    print("\n  contiguous runs: %s"
          % [(r[0], len(r)) for r in sorted(runs, key=lambda r: -len(r))])

    # Same census, but for anything on the 1..100 attribute scale, in case a
    # hidden column is stored the way the visible ones are.
    print("\n=== unclaimed columns on the 1..100 scale (>=98%%, >=40 distinct) ===")
    wide = []
    for off in range(STRIDE):
        if off in CLAIMED:
            continue
        h = hist[off]
        tot = sum(h.values())
        if not tot:
            continue
        in100 = sum(c for v, c in h.items() if 1 <= v <= 100)
        if in100 / tot >= 0.98 and len(h) >= 40:
            mean = sum(v * c for v, c in h.items()) / tot
            wide.append((off, mean, len(h)))
    for off, mean, nd in wide:
        print("  +%-4d mean %5.2f   %d distinct" % (off, mean, nd))
    print("  -> %d such columns" % len(wide))

    # ------------------------------------------- 2. the candidate in detail
    print("\n=== the eight columns at +%d, over %d loaded players ===" % (CAND, len(sample)))
    for k in range(CAND_LEN):
        h = hist[CAND + k]
        tot = sum(h.values())
        mean = sum(v * c for v, c in h.items()) / tot
        bars = " ".join("%d:%.1f%%" % (v, 100.0 * h.get(v, 0) / tot)
                        for v in range(1, 21))
        print("+%d  col %d  mean %5.2f  min %d  max %d" % (CAND + k, k, mean, min(h), max(h)))
        print("      %s" % bars)

    # ------------------------------------------------- 3. labelled players
    print("\n=== the five labelled players, bytes 744..800 ===")
    by_uid = {}
    for a, d in records:
        uid = int.from_bytes(d[OFF_UID:OFF_UID + 4], "little")
        if uid in WANT:
            by_uid[uid] = (a, d)
    for uid, lab in WANT.items():
        if uid not in by_uid:
            print("  MISSING %s (uid %d)" % (lab, uid))
            continue
        a, d = by_uid[uid]
        print("  %-26s @0x%x  +760..767 = %s"
              % (lab, a, list(d[CAND:CAND + CAND_LEN])))

    # ------------------------------------------------------ 4. Celtic squad
    print("\n=== named players, for a Genie Scout cross-check ===")
    clubcache = {}

    def club_of(d):
        t = int.from_bytes(d[OFF_TEAM:OFF_TEAM + 8], "little")
        if not (PTR_LO < t < PTR_HI):
            return None
        if t in clubcache:
            return clubcache[t]
        c = int.from_bytes(p.read(t + OFF_T_CLUB, 8) or b"\0" * 8, "little")
        nm = read_name(p, c + OFF_CL_NAME) if PTR_LO < c < PTR_HI else None
        clubcache[t] = nm
        return nm

    out = {"module_base": "0x%x" % base, "candidate_offset": CAND,
           "attrlike": attrlike, "wide": wide, "players": []}

    shown = 0
    for a, d in loaded:
        if shown >= 40:
            break
        nm = club_of(d)
        if nm != "Celtic":
            continue
        first = read_name(p, a + OFF_FIRST) or ""
        last = read_name(p, a + OFF_LAST) or ""
        ca = int.from_bytes(d[OFF_CA:OFF_CA + 2], "little")
        pa = int.from_bytes(d[OFF_PA:OFF_PA + 2], "little")
        vals = list(d[CAND:CAND + CAND_LEN])
        det = d[OFF_ATTR + 51]      # Determination, raw 1..100
        rec = {"name": ("%s %s" % (first, last)).strip(), "uid":
               int.from_bytes(d[OFF_UID:OFF_UID + 4], "little"),
               "ca": ca, "pa": pa, "determination_disp": max(1, int(det / 5 + 0.5)),
               "person_block": vals}
        out["players"].append(rec)
        print("  %-28s uid %-11d CA %3d PA %3d  Det %2d  +760 = %s"
              % (rec["name"], rec["uid"], ca, pa, rec["determination_disp"], vals))
        shown += 1
    if not shown:
        print("  no Celtic players found - club short names seen:",
              sorted(set(v for v in clubcache.values() if v))[:20])

    for uid, lab in WANT.items():
        if uid in by_uid:
            a, d = by_uid[uid]
            out["players"].append({
                "name": lab, "uid": uid,
                "ca": int.from_bytes(d[OFF_CA:OFF_CA + 2], "little"),
                "pa": int.from_bytes(d[OFF_PA:OFF_PA + 2], "little"),
                "determination_disp": max(1, int(d[OFF_ATTR + 51] / 5 + 0.5)),
                "person_block": list(d[CAND:CAND + CAND_LEN]),
                "hex_744_800": d[744:800].hex()})

    mk.jdump(out, os.path.join(mk.RESULTS, "b1_hidden.json"))
    print("\nwrote results/b1_hidden.json in %.1fs total" % (time.time() - t0))
