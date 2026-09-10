"""Job 07 - solve the db::ACTUAL_PLAYER record layout, then find Alex Mills.

We now know: 124,058 records of exactly 968 bytes, contiguous, all beginning
with the db::ACTUAL_PLAYER vtable. That turns layout discovery from guesswork
into statistics.

Trick that makes it fast: concatenate the records into one blob, then
blob[offset::968] is a C-speed slice giving that byte offset across EVERY
player at once. A column that is an attribute looks completely different from
a column that is part of a pointer - attributes cluster in a small range with
a spread of values, pointers are high-entropy.

Then we find Mills by scoring each record's attribute region against his 36
known values, trying 1-20, 1-100 (x5) and 1-200 (x10) storage scales.
"""

import collections
import os
import time

import memkit as mk

VT = 0x7FFEB34D9828          # db::ACTUAL_PLAYER, from job 05
STRIDE = 968

MILLS = [8, 10, 7, 12, 13, 9, 15, 12, 13, 12,
         3, 1, 4, 8,
         16, 17, 14, 14, 18, 16, 17, 11, 6, 9, 16, 16, 13, 15,
         14, 14, 16, 12, 17, 16, 15, 16]
TARGET = collections.Counter(MILLS)

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))

with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    print("game_plugin.dll base 0x%x" % gp["base"])

    # ------------------------------------------------ locate every record
    needle = VT.to_bytes(8, "little")
    addrs = []
    t0 = time.time()
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for i in mk.find_needle(data, needle, align=8):
                addrs.append(a0 + i)
            off += n
    addrs.sort()
    print("found %d db::ACTUAL_PLAYER records in %.1fs" % (len(addrs), time.time() - t0))
    if not addrs:
        raise SystemExit("vtable not found - FM restarted? re-run job05")

    # group into contiguous stride-968 blocks and bulk-read
    t0 = time.time()
    blob = bytearray()
    kept = []
    i = 0
    while i < len(addrs):
        j = i
        while j + 1 < len(addrs) and addrs[j + 1] - addrs[j] == STRIDE:
            j += 1
        cnt = j - i + 1
        data = p.read_safe(addrs[i], cnt * STRIDE)
        if len(data) == cnt * STRIDE:
            blob.extend(data)
            kept.extend(addrs[i:j + 1])
        i = j + 1
    blob = bytes(blob)
    NREC = len(kept)
    print("read %d records (%.1f MB) in %.1fs" % (NREC, len(blob) / 1048576, time.time() - t0))

    # ------------------------------------------------- per-column analysis
    SAMPLE = min(NREC, 30000)
    sblob = blob[: SAMPLE * STRIDE]
    cols = []
    t0 = time.time()
    tbl20 = bytes(1 if 1 <= b <= 20 else 0 for b in range(256))
    tbl100 = bytes(1 if 1 <= b <= 100 else 0 for b in range(256))
    for o in range(STRIDE):
        col = sblob[o::STRIDE]
        n20 = col.translate(tbl20).count(1)
        n100 = col.translate(tbl100).count(1)
        distinct = len(set(col))
        cols.append({"o": o, "p20": n20 / len(col), "p100": n100 / len(col),
                     "distinct": distinct, "min": min(col), "max": max(col),
                     "mean": sum(col) / len(col)})
    print("column stats over %d records in %.1fs\n" % (SAMPLE, time.time() - t0))

    def cls(c):
        if c["p20"] > 0.97 and c["distinct"] >= 10:
            return "A"          # attribute-shaped, 1..20
        if c["p20"] > 0.97:
            return "a"          # small but few distinct values (flag/position?)
        if c["p100"] > 0.97 and c["distinct"] >= 25:
            return "H"          # 1..100 scale
        if c["p100"] > 0.97:
            return "h"
        if c["distinct"] <= 2:
            return "."
        return "?"

    cmap = "".join(cls(c) for c in cols)
    print("=== column class map (offset 0..967, 64 per row) ===")
    print("  A=1..20 many values   a=1..20 few   H=1..100 many   h=1..100 few   ?=other   .=constant")
    for row in range(0, STRIDE, 64):
        print("  %4d  %s" % (row, cmap[row:row + 64]))

    def regions_of(chars, minlen=6):
        out = []
        i = 0
        while i < STRIDE:
            if cmap[i] in chars:
                j = i
                while j < STRIDE and cmap[j] in chars:
                    j += 1
                if j - i >= minlen:
                    out.append((i, j - i))
                i = j
            else:
                i += 1
        return out

    ra = regions_of("Aa")
    rh = regions_of("Hh")
    print("\ncontiguous 1..20 regions : %s" % [(o, l) for o, l in ra])
    print("contiguous 1..100 regions: %s" % [(o, l) for o, l in rh])

    # ------------------------------------------------------- find Mills
    print("\n=== searching all %d records for Alex Mills ===" % NREC)
    best = []
    for label, regs, scale in (("1..20 x1", ra, 1), ("1..100 x5", rh, 5), ("1..200 x10", rh, 10)):
        for o, L in regs:
            if L < 20:
                continue
            colblock = [blob[k * STRIDE + o: k * STRIDE + o + L] for k in range(NREC)]
            for k, seg in enumerate(colblock):
                if scale == 1:
                    vals = seg
                else:
                    vals = bytes(min(20, max(0, (b + scale // 2) // scale)) for b in seg)
                c = collections.Counter(vals)
                s = sum(min(c[v], TARGET[v]) for v in TARGET)
                if s >= 26:
                    best.append((s, k, o, L, label, scale, seg))
    best.sort(key=lambda x: -x[0])
    print("candidates scoring >= 26/36 : %d" % len(best))
    for s, k, o, L, label, scale, seg in best[:15]:
        print("\n--- score %2d/36  record #%d @ 0x%x  region +%d len %d  (%s) ---"
              % (s, k, kept[k], o, L, label))
        print("    raw    : %s" % " ".join("%3d" % b for b in seg))
        if scale != 1:
            print("    /%-2d    : %s" % (scale, " ".join("%3d" % ((b + scale // 2) // scale) for b in seg)))

    if best:
        s, k, o, L, label, scale, seg = best[0]
        a = kept[k]
        print("\n\n=== FULL 968-BYTE RECORD for best match (record #%d @ 0x%x) ===" % (k, a))
        print(mk.hexdump(blob[k * STRIDE:(k + 1) * STRIDE], a))

    mk.jdump({"vtable": "0x%x" % VT, "stride": STRIDE, "records": NREC,
              "first_addr": "0x%x" % kept[0], "last_addr": "0x%x" % kept[-1],
              "column_map": cmap,
              "cols": cols,
              "regions_1_20": ra, "regions_1_100": rh,
              "mills": [{"score": s, "rec": k, "addr": "0x%x" % kept[k], "off": o,
                         "len": L, "mode": label, "bytes": list(seg)}
                        for s, k, o, L, label, sc, seg in best[:200]]},
             os.path.join(mk.RESULTS, "07_layout.json"))
    print("\nwrote results/07_layout.json")
