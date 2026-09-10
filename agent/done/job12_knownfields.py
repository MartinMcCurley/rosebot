"""Job 12 - map the rest of the record using Mills' known values.

From his Genie Scout profile we know a lot of ground truth for uid 2002131583:
  CA 158, PA 180, height 180cm, 2 caps, age 21, DOB 12.12.2010
  Reputation home 7110 / current 7567 / world 3926
  Value 32,566,530  Sale value 88,199,980  Wage 27,500/week
  Feet: left 10, right 20
  Hidden: Consistency 15, Dirtiness 8, Imp.Matches 14, Injury Proneness 3, Versatility 13
  Traits: Adaptability 11, Ambition 15, Controversy 10, Loyalty 7,
          Pressure 14, Professionalism 17, Sportsmanship 12, Temperament 5
  Condition 93%, Fitness 95.0%, Match exercise 80.1%, Jadedness -308

Search his 968 bytes for every plausible encoding of each and report the hits.
Attributes live on a 1..100 scale, so a displayed N is searched as N and 5N+-2.
"""

import collections
import os

import memkit as mk

VT, STRIDE = 0x7FFEB34D9828, 968
ID_OFF, MILLS_ID = 660, 2002131583
ATT_OFF, ATT_LEN = 351, 54
POS_OFF, POS_LEN = 336, 15

SCALAR = {                      # value : label   (searched as-is, u8/u16/u32)
    158: "CA", 180: "PA / height 180cm", 21: "age", 2: "caps",
    7110: "reputation home", 7567: "reputation current", 3926: "reputation world",
    32566530: "value", 88199980: "sale value", 27500: "wage/week",
    2036: "contract expiry year", 2010: "DOB year",
    308: "jadedness (abs)", 931: "condition?", 950: "fitness?", 801: "match exercise?",
    648: "prob. of development?", 731: "best rating?",
}
ATTR20 = {                      # displayed 1..20 -> expect raw ~5N
    "Consistency": 15, "Dirtiness": 8, "ImpMatches": 14, "InjuryProneness": 3,
    "Versatility": 13, "Adaptability": 11, "Ambition": 15, "Controversy": 10,
    "Loyalty": 7, "Pressure": 14, "Professionalism": 17, "Sportsmanship": 12,
    "Temperament": 5, "LeftFoot": 10, "RightFoot": 20,
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    needle = VT.to_bytes(8, "little")
    addrs = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                addrs.append(r["base"] + off + i)
            off += n
    addrs.sort()
    rec = None
    for a in addrs:
        d = p.read_safe(a, STRIDE)
        if len(d) == STRIDE and int.from_bytes(d[ID_OFF:ID_OFF + 4], "little") == MILLS_ID:
            rec, recaddr = d, a
            break
    print("Mills record @ 0x%x\n" % recaddr)

    def hits(val, widths=(1, 2, 4)):
        out = []
        for w in widths:
            if val >= 256 ** w:
                continue
            b = val.to_bytes(w, "little")
            i = rec.find(b)
            while i != -1:
                out.append((i, w))
                i = rec.find(b, i + 1)
        return out

    print("=== scalar fields ===")
    for val, label in sorted(SCALAR.items()):
        h = [(o, w) for o, w in hits(val) if not (ATT_OFF <= o < ATT_OFF + ATT_LEN and w == 1)]
        # keep only the widest match at each offset, and ignore w=1 noise for big labels
        h = [(o, w) for o, w in h if not (w == 1 and val < 256 and len(h) > 12)]
        print("%-26s %8d : %s" % (label, val,
              ", ".join("+%d(u%d)" % (o, w * 8) for o, w in h[:14]) or "not found"))

    print("\n=== hidden attributes / traits (expect raw ~5N inside +%d..+%d) ==="
          % (ATT_OFF, ATT_OFF + ATT_LEN - 1))
    seg = rec[ATT_OFF:ATT_OFF + ATT_LEN]
    for name, n in sorted(ATTR20.items(), key=lambda kv: -kv[1]):
        cands = [i for i, b in enumerate(seg) if abs(b - 5 * n) <= 2]
        print("  %-18s disp %2d  raw~%3d  -> columns %s"
              % (name, n, 5 * n, cands if cands else "none"))

    print("\n=== every u16 in the record with a 'plausible' value ===")
    for o in range(0, STRIDE - 1, 2):
        if ATT_OFF <= o < ATT_OFF + ATT_LEN or POS_OFF <= o < POS_OFF + POS_LEN:
            continue
        v = int.from_bytes(rec[o:o + 2], "little")
        if v in (158, 180, 7110, 7567, 3926, 2010, 2036, 21, 2):
            print("  +%3d u16 = %6d   <-- matches a known value" % (o, v))

    print("\n=== full record, 8 bytes per line with u32/u64 views ===")
    for o in range(0, STRIDE, 8):
        u32a = int.from_bytes(rec[o:o + 4], "little")
        u32b = int.from_bytes(rec[o + 4:o + 8], "little")
        print("  +%3d  %s   u32=%-11d %-11d" %
              (o, " ".join("%02x" % b for b in rec[o:o + 8]), u32a, u32b))

    mk.jdump({"addr": "0x%x" % recaddr, "hex": rec.hex()},
             os.path.join(mk.RESULTS, "12_mills_record.json"))
