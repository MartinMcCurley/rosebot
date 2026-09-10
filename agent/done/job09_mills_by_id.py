"""Job 09 - find Alex Mills by his in-game unique ID (2002131583).

An ID is a far better key than attribute values: it is unique, wide, and
appears verbatim. Find which byte offset inside the 968-byte
db::ACTUAL_PLAYER record holds it, and we can then read ANY player by ID -
which is exactly the primitive a Genie Scout clone needs.
"""

import collections
import os
import struct

import memkit as mk

VT = 0x7FFEB34D9828
STRIDE = 968
POS_OFF, POS_LEN = 336, 15
ATT_OFF, ATT_LEN = 351, 54
MILLS_ID = 2002131583

MILLS = [8, 10, 7, 12, 13, 9, 15, 12, 13, 12,
         3, 1, 4, 8,
         16, 17, 14, 14, 18, 16, 17, 11, 6, 9, 16, 16, 13, 15,
         14, 14, 16, 12, 17, 16, 15, 16]

def disp(raw):
    return int((raw + 2.5) // 5)

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))
print("looking for ID %d (0x%08x)\n" % (MILLS_ID, MILLS_ID))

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
    print("%d records loaded\n" % N)

    # ---- which offset holds the ID?  test every 4-byte offset as a column
    idb = MILLS_ID.to_bytes(4, "little")
    found = []
    for o in range(0, STRIDE - 3):
        col = blob[o::STRIDE]          # not usable directly for 4-byte; do explicit
        pass
    # explicit: scan each record for the 4-byte pattern
    per_off = collections.Counter()
    rec_hits = []
    for k in range(N):
        rec = blob[k * STRIDE:(k + 1) * STRIDE]
        pos = rec.find(idb)
        while pos != -1:
            per_off[pos] += 1
            rec_hits.append((k, pos))
            pos = rec.find(idb, pos + 1)
    print("=== offsets inside the record where the ID appears ===")
    for o, c in per_off.most_common(10):
        print("   +%d (0x%x) : %d record(s)" % (o, o, c))

    if not rec_hits:
        print("\nID not found inside any db::ACTUAL_PLAYER record.")
        print("Scanning whole heap for the value instead...")
        anywhere = []
        for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
            off = 0
            while off < r["size"]:
                n = min(64 << 20, r["size"] - off)
                data = p.read(r["base"] + off, n)
                if len(data) < n:
                    data = p.read_safe(r["base"] + off, n)
                for i in mk.find_needle(data, idb):
                    anywhere.append(r["base"] + off + i)
                off += n
        print("found %d occurrences in the heap" % len(anywhere))
        for a in anywhere[:12]:
            lo = (a - 96) & ~0xF
            print("\n  @ 0x%x" % a)
            print(mk.hexdump(p.read_safe(lo, 256), lo))
        raise SystemExit(0)

    # ---- Mills' record
    for k, o in rec_hits[:4]:
        a = kept[k]
        rec = blob[k * STRIDE:(k + 1) * STRIDE]
        seg = rec[ATT_OFF:ATT_OFF + ATT_LEN]
        pos = rec[POS_OFF:POS_OFF + POS_LEN]
        d = [disp(b) for b in seg]
        print("\n" + "=" * 74)
        print("ALEX MILLS  record #%d @ 0x%x   (ID at +%d)" % (k, a, o))
        print("=" * 74)
        print("positions (+%d) : %s" % (POS_OFF, " ".join("%2d" % b for b in pos)))
        print("raw attrs (+%d) : %s" % (ATT_OFF, " ".join("%3d" % b for b in seg)))
        print("displayed      : %s" % " ".join("%3d" % v for v in d))
        want = collections.Counter(MILLS)
        got = collections.Counter(d)
        print("\nknown 36 values covered? %s" % all(got[v] >= want[v] for v in want))
        print("missing: %s" % sorted((want - got).elements()))
        print("leftover (should be GK + hidden): %s" % sorted((got - want).elements()))
        print("\nfull 968-byte record:")
        print(mk.hexdump(rec, a))

        mk.jdump({"id": MILLS_ID, "id_offset": o, "record": k, "addr": "0x%x" % a,
                  "stride": STRIDE, "att_off": ATT_OFF, "att_len": ATT_LEN,
                  "pos_off": POS_OFF, "pos_len": POS_LEN,
                  "raw": list(seg), "displayed": d, "positions": list(pos),
                  "record_hex": rec.hex()},
                 os.path.join(mk.RESULTS, "09_mills.json"))

    # ---- now that we know the ID offset, prove we can read any player by ID
    o = per_off.most_common(1)[0][0]
    ids = {}
    for k in range(N):
        v = int.from_bytes(blob[k * STRIDE + o: k * STRIDE + o + 4], "little")
        ids[v] = k
    print("\n=== ID field validated at +%d ===" % o)
    print("distinct IDs across %d records: %d  (unique: %s)"
          % (N, len(ids), len(ids) == N))
    sample = sorted(ids)[:5] + sorted(ids)[-5:]
    print("id range: %d .. %d" % (min(ids), max(ids)))
    print("sample ids: %s" % sample)
    mk.jdump({"id_offset": o, "count": N, "unique": len(ids) == N,
              "min": min(ids), "max": max(ids)},
             os.path.join(mk.RESULTS, "09_idfield.json"))
