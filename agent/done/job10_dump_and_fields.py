"""Job 10 - dump every player, and hunt the remaining fields (CA/PA, DOB, club).

Confirmed layout of db::ACTUAL_PLAYER (968 bytes):
  +336..350  15 x u8   position familiarity, 1..20
  +351..404  54 x u8   attributes, 1..100, displayed = round(raw/5)
  +660, +664 u32       unique ID (stored twice)

Remaining unknowns hunted here by correlation across all 124,058 records:
  CA  - a field in 0..200 that correlates strongly with the attribute total
  PA  - similar, but always >= CA
  DOB - a field that is roughly uniform and orders players by age
"""

import collections
import csv
import os
import struct

import memkit as mk

VT = 0x7FFEB34D9828
STRIDE = 968
POS_OFF, POS_LEN = 336, 15
ATT_OFF, ATT_LEN = 351, 54
ID_OFF = 660
MILLS_ID = 2002131583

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
    print("%d records" % N)

    attsum = []
    for k in range(N):
        s = blob[k * STRIDE + ATT_OFF: k * STRIDE + ATT_OFF + ATT_LEN]
        attsum.append(sum(s))
    mean_s = sum(attsum) / N

    # ---- hunt for CA: u16 column in 0..250 correlating with attribute total
    print("\n=== hunting CA / PA (u16 columns correlated with attribute total) ===")
    best = []
    for o in range(0, STRIDE - 1, 2):
        if ATT_OFF <= o < ATT_OFF + ATT_LEN or POS_OFF <= o < POS_OFF + POS_LEN:
            continue
        col = []
        ok = True
        for k in range(0, N, 7):                     # sample every 7th for speed
            v = int.from_bytes(blob[k * STRIDE + o: k * STRIDE + o + 2], "little")
            if v > 250:
                ok = False
                break
            col.append(v)
        if not ok or len(col) < 100:
            continue
        idx = list(range(0, N, 7))[:len(col)]
        sub = [attsum[i] for i in idx]
        mc = sum(col) / len(col); ms = sum(sub) / len(sub)
        num = sum((a - mc) * (b - ms) for a, b in zip(col, sub))
        d1 = sum((a - mc) ** 2 for a in col) ** 0.5
        d2 = sum((b - ms) ** 2 for b in sub) ** 0.5
        if d1 and d2:
            best.append((num / (d1 * d2), o, mc, max(col)))
    best.sort(key=lambda x: -abs(x[0]))
    print("%8s %6s %8s %6s" % ("corr", "off", "mean", "max"))
    for c, o, mc, mx in best[:14]:
        print("%8.3f %6d %8.1f %6d" % (c, o, mc, mx))

    # ---- Mills' record decoded every which way, looking for his DOB
    k = next(i for i in range(N)
             if int.from_bytes(blob[i * STRIDE + ID_OFF: i * STRIDE + ID_OFF + 4], "little") == MILLS_ID)
    rec = blob[k * STRIDE:(k + 1) * STRIDE]
    print("\n=== Mills' record: fields that could encode 12 Dec 2010 ===")
    print("%6s %8s %12s   %s" % ("off", "u16", "u32", "note"))
    for o in range(0, STRIDE - 3):
        u16 = int.from_bytes(rec[o:o + 2], "little")
        u32 = int.from_bytes(rec[o:o + 4], "little")
        notes = []
        if u16 == 2010: notes.append("u16 == year 2010")
        if u16 in (14955, 40522, 40524): notes.append("u16 day-count")
        if u32 in (14955, 40522, 40524, 150095): notes.append("u32 day-count")
        if 5000 <= u16 <= 6000: notes.append("u16 ~ days since 2010?")
        if notes:
            print("%6d %8d %12d   %s" % (o, u16, u32, "; ".join(notes)))

    # ---- write the full dump
    out = os.path.join(mk.RESULTS, "10_players.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["addr", "uid", "attr_total"]
                   + ["pos%02d" % i for i in range(POS_LEN)]
                   + ["a%02d_raw" % i for i in range(ATT_LEN)]
                   + ["a%02d_disp" % i for i in range(ATT_LEN)])
        for k in range(N):
            base = k * STRIDE
            uid = int.from_bytes(blob[base + ID_OFF: base + ID_OFF + 4], "little")
            pos = blob[base + POS_OFF: base + POS_OFF + POS_LEN]
            att = blob[base + ATT_OFF: base + ATT_OFF + ATT_LEN]
            w.writerow(["0x%x" % kept[k], uid, sum(att)]
                       + list(pos) + list(att)
                       + [int((b + 2.5) // 5) or 1 for b in att])
    print("\nwrote %s (%d players)" % (out, N))
    print("Mills is uid %d at row with addr 0x%x" % (MILLS_ID, kept[k]))
