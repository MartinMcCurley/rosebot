"""Job b2 - work out which of the eight columns at +760 is which.

Job b1 proved the block: exactly one contiguous run of 1..20 byte columns
exists anywhere in the unclaimed part of the 968-byte record, it is eight
wide, it sits at +760 between two pointers and just before the date of
birth, and every one of 31,332 loaded players has all eight populated. Those
are FM's eight person attributes - Adaptability, Ambition, Controversy,
Loyalty, Pressure, Professionalism, Sportsmanship, Temperament - the ones
the 54-byte attribute block does not carry.

Which column is which is the open question. Two independent handles on it:

  1. Correlation with attributes we already read. SI's data generation links
     these - Sportsmanship runs against Dirtiness, Professionalism with
     Determination and Work Rate, Temperament against Aggression.
  2. The names at each extreme. Among well-known players the top of the
     Controversy column should read as a list of troublemakers and the top
     of Professionalism as a list of model pros. That is eyeball-checkable
     in a way a correlation coefficient is not.
"""

import math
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
OFF_REP_CUR, OFF_REP_WORLD = 608, 610
OFF_UID = 660
OFF_FIRST, OFF_LAST = 728, 736
OFF_DOB = 784
OFF_TEAM = 304
OFF_T_CLUB, OFF_CL_NAME = 48, 256
CAND, CAND_LEN = 760, 8

PTR_LO, PTR_HI = 0x10000000000, 0x7FF000000000

# index within the 54-byte block -> label, for the attributes worth
# correlating against
REF = {
    41: "Dirtiness", 45: "Aggression", 51: "Determination", 29: "WorkRate",
    52: "Composure", 53: "Concentration", 44: "Consistency",
    47: "ImportantMatches", 48: "InjuryProneness", 50: "NaturalFitness",
    43: "Bravery", 40: "Leadership", 28: "Teamwork", 17: "Anticipation",
    18: "Decisions", 37: "Stamina", 26: "Flair",
}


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


def pearson(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sxx = syy = 0.0
    for x, y in zip(xs, ys):
        dx, dy = x - mx, y - my
        sxy += dx * dy
        sxx += dx * dx
        syy += dy * dy
    if sxx <= 0 or syy <= 0:
        return 0.0
    return sxy / math.sqrt(sxx * syy)


pid, exe = mk.find_fm()
t0 = time.time()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    vt = gp["base"] + VT_RVA
    needle = vt.to_bytes(8, "little")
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
    print("attached to %s - %d players with attributes, %.1fs"
          % (exe, len(recs), time.time() - t0))

    cols = [[rec[CAND + k] for _a, rec in recs] for k in range(CAND_LEN)]

    # ------------------------------------------------------ correlations
    print("\n=== correlation of each person column with known attributes ===")
    print("      " + "".join("  col%d " % k for k in range(CAND_LEN)))
    for idx in sorted(REF):
        ref = [max(1, int(rec[OFF_ATTR + idx] / 5 + 0.5)) for _a, rec in recs]
        row = "".join(" %+5.2f" % pearson(cols[k], ref) for k in range(CAND_LEN))
        print("%-18s%s" % (REF[idx], row))
    for label, off, size in (("CA", OFF_CA, 2), ("PA", OFF_PA, 2),
                             ("ReputationWorld", OFF_REP_WORLD, 2)):
        ref = [int.from_bytes(rec[off:off + size], "little") for _a, rec in recs]
        row = "".join(" %+5.2f" % pearson(cols[k], ref) for k in range(CAND_LEN))
        print("%-18s%s" % (label, row))

    print("\n=== correlation between the eight columns themselves ===")
    print("      " + "".join("  col%d " % k for k in range(CAND_LEN)))
    for a in range(CAND_LEN):
        print("col%-15d%s" % (a, "".join(" %+5.2f" % pearson(cols[a], cols[b])
                                         for b in range(CAND_LEN))))

    # ------------------------------------------------- extremes, by name
    # Restrict to well-known players so the names mean something.
    famous = sorted(recs,
                    key=lambda ar: -int.from_bytes(ar[1][OFF_REP_WORLD:OFF_REP_WORLD + 2],
                                                   "little"))[:1200]
    print("\nnaming the %d best-known players..." % len(famous))
    named = []
    for a, rec in famous:
        first = read_name(p, a + OFF_FIRST) or ""
        last = read_name(p, a + OFF_LAST) or ""
        nm = ("%s %s" % (first, last)).strip()
        if nm:
            named.append((nm, rec))
    print("resolved %d names" % len(named))

    for k in range(CAND_LEN):
        order = sorted(named, key=lambda nr: -nr[1][CAND + k])
        print("\n--- col %d (+%d) ---" % (k, CAND + k))
        print("  highest: " + ", ".join("%s %d" % (nm, rec[CAND + k])
                                        for nm, rec in order[:14]))
        print("  lowest:  " + ", ".join("%s %d" % (nm, rec[CAND + k])
                                        for nm, rec in order[-14:]))

    mk.jdump({"cols": {str(k): cols[k][:0] for k in range(CAND_LEN)},
              "sample": [{"name": nm, "person": list(rec[CAND:CAND + CAND_LEN])}
                         for nm, rec in named[:400]]},
             os.path.join(mk.RESULTS, "b2_names.json"))
    print("\ndone in %.1fs" % (time.time() - t0))
