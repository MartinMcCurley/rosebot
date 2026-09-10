"""Job 08 - characterise the attribute region and narrow Alex Mills.

Established so far:
  db::ACTUAL_PLAYER, 968-byte records, 124,058 of them, contiguous pool
  +336..350  15 bytes, 1..20   -> position familiarity
  +351..404  54 bytes, 1..100  -> attributes, displayed = round(raw/5)

This job:
  1. per-column detail for +330..+420 across ALL records
  2. tests the /5 scale (is raw uniform, or clustered on multiples of 5?)
  3. finds the goalkeeping columns by correlating with the GK position rating
  4. counts how many records contain Mills' exact 36-value multiset
  5. follows the record's heap pointers, looking for identity/name data
"""

import collections
import os
import time

import memkit as mk

VT = 0x7FFEB34D9828
STRIDE = 968
POS_OFF, POS_LEN = 336, 15
ATT_OFF, ATT_LEN = 351, 54

MILLS = [8, 10, 7, 12, 13, 9, 15, 12, 13, 12,
         3, 1, 4, 8,
         16, 17, 14, 14, 18, 16, 17, 11, 6, 9, 16, 16, 13, 15,
         14, 14, 16, 12, 17, 16, 15, 16]
TARGET = collections.Counter(MILLS)

def disp(raw):
    return int((raw + 2.5) // 5)

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    needle = VT.to_bytes(8, "little")
    addrs = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(data, needle, align=8):
                addrs.append(r["base"] + off + i)
            off += n
    addrs.sort()
    blob = bytearray(); kept = []
    i = 0
    while i < len(addrs):
        j = i
        while j + 1 < len(addrs) and addrs[j + 1] - addrs[j] == STRIDE:
            j += 1
        c = j - i + 1
        d = p.read_safe(addrs[i], c * STRIDE)
        if len(d) == c * STRIDE:
            blob.extend(d); kept.extend(addrs[i:j + 1])
        i = j + 1
    blob = bytes(blob); N = len(kept)
    print("%d records, %.1f MB\n" % (N, len(blob) / 1048576))

    # ---------------------------------------------------- 1. column detail
    print("=== per-column detail, offsets 330..420 (all %d records) ===" % N)
    print("%5s %6s %6s %6s %8s %8s  %s" % ("off", "min", "max", "mean", "distinct", "%1..20", "top values"))
    colcache = {}
    for o in range(330, 421):
        col = blob[o::STRIDE]
        colcache[o] = col
        cnt = collections.Counter(col)
        n20 = sum(v for k, v in cnt.items() if 1 <= k <= 20)
        print("%5d %6d %6d %6.1f %8d %7.1f%%  %s"
              % (o, min(col), max(col), sum(col) / len(col), len(cnt),
                 100.0 * n20 / len(col),
                 ", ".join("%d:%d" % (k, v) for k, v in cnt.most_common(5))))

    # ------------------------------------------------------- 2. /5 scale
    print("\n=== scale check: raw value mod 5 across the attribute region ===")
    mod = collections.Counter()
    allv = collections.Counter()
    for o in range(ATT_OFF, ATT_OFF + ATT_LEN):
        for b in colcache.get(o, blob[o::STRIDE]):
            mod[b % 5] += 1
            allv[b] += 1
    tot = sum(mod.values())
    for k in range(5):
        print("   raw %% 5 == %d : %10d  (%5.2f%%)" % (k, mod[k], 100.0 * mod[k] / tot))
    print("   -> if flat ~20%% each, attributes carry real sub-precision (not just displayed*5)")
    print("   raw value range: %d..%d" % (min(allv), max(allv)))

    # ------------------------------- 3. which columns are goalkeeping ones
    gkpos = blob[POS_OFF::STRIDE]            # first position slot
    gk_idx = [i for i, v in enumerate(gkpos) if v >= 18]
    out_idx = [i for i, v in enumerate(gkpos) if v <= 2]
    print("\n=== goalkeeper detection via position slot +%d ===" % POS_OFF)
    print("records with pos[0] >= 18 (likely GK): %d ; <= 2 (likely outfield): %d"
          % (len(gk_idx), len(out_idx)))
    if gk_idx and out_idx:
        print("\n%5s %10s %10s %8s   %s" % ("off", "mean(GK)", "mean(out)", "diff", "verdict"))
        for o in range(ATT_OFF, ATT_OFF + ATT_LEN):
            col = colcache.get(o, blob[o::STRIDE])
            mg = sum(col[i] for i in gk_idx) / len(gk_idx)
            mo = sum(col[i] for i in out_idx) / len(out_idx)
            v = "GK ATTRIBUTE" if mg - mo > 15 else ("outfield" if mo - mg > 15 else "")
            print("%5d %10.1f %10.1f %8.1f   %s" % (o, mg, mo, mg - mo, v))

    # ---------------------------------------------- 4. narrow Mills
    print("\n=== records containing Mills' exact 36-value multiset ===")
    hits = []
    for k in range(N):
        seg = blob[k * STRIDE + ATT_OFF: k * STRIDE + ATT_OFF + ATT_LEN]
        c = collections.Counter(disp(b) for b in seg)
        if all(c[v] >= TARGET[v] for v in TARGET):
            hits.append(k)
    print("exact-containment matches: %d" % len(hits))
    for k in hits[:10]:
        seg = blob[k * STRIDE + ATT_OFF: k * STRIDE + ATT_OFF + ATT_LEN]
        pos = blob[k * STRIDE + POS_OFF: k * STRIDE + POS_OFF + POS_LEN]
        print("\n  record #%d @ 0x%x" % (k, kept[k]))
        print("    positions : %s" % " ".join("%2d" % b for b in pos))
        print("    raw attrs : %s" % " ".join("%3d" % b for b in seg))
        print("    displayed : %s" % " ".join("%3d" % disp(b) for b in seg))
        leftover = collections.Counter(disp(b) for b in seg) - TARGET
        print("    leftover  : %s" % sorted(leftover.elements()))

    # ------------------------------- 5. what do the record's pointers point to
    if hits:
        k = hits[0]; a = kept[k]
        print("\n=== heap pointers inside record #%d ===" % k)
        rec = blob[k * STRIDE:(k + 1) * STRIDE]
        for o in range(0, 64, 8):
            v = int.from_bytes(rec[o:o + 8], "little")
            if v > 0x10000000000 and v < 0x7FF000000000:
                d = p.read(v, 128)
                print("\n  +0x%02x -> 0x%x" % (o, v))
                if d:
                    print(mk.hexdump(d, v))

    mk.jdump({"records": N, "att_off": ATT_OFF, "att_len": ATT_LEN,
              "pos_off": POS_OFF, "pos_len": POS_LEN,
              "mills_candidates": [{"rec": k, "addr": "0x%x" % kept[k],
                                    "raw": list(blob[k * STRIDE + ATT_OFF: k * STRIDE + ATT_OFF + ATT_LEN]),
                                    "pos": list(blob[k * STRIDE + POS_OFF: k * STRIDE + POS_OFF + POS_LEN])}
                                   for k in hits[:500]]},
             os.path.join(mk.RESULTS, "08_attrmap.json"))
    print("\nwrote results/08_attrmap.json")
