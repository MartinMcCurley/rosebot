"""Job 11 - identify each of the 15 position slots from the population.

Hypothesised order (from Genie Scout's own list):
  0 GK  1 SW  2 DL  3 DC  4 DR  5 WBL  6 WBR  7 DM  8 ML  9 MC  10 MR
  11 AML  12 AMC  13 AMR  14 ST

Two independent tests across all 124,058 players:
  (a) how many players are NATURAL (20) in each slot - SW should be near zero
      in a modern DB, DC/MC/ST should be the most common
  (b) mean of each attribute column for players natural in that slot - the
      slot whose players have the highest Finishing is ST, highest Crossing
      is a wide slot, and so on. This labels attributes AND positions at once.
"""

import collections
import os

import memkit as mk

VT = 0x7FFEB34D9828
STRIDE, POS_OFF, POS_LEN, ATT_OFF, ATT_LEN = 968, 336, 15, 351, 54
NAMES = ["GK", "SW", "DL", "DC", "DR", "WBL", "WBR", "DM",
         "ML", "MC", "MR", "AML", "AMC", "AMR", "ST"]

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

poscols = [blob[POS_OFF + s::STRIDE] for s in range(POS_LEN)]
attcols = [blob[ATT_OFF + a::STRIDE] for a in range(ATT_LEN)]

print("=== (a) how many players are natural (>=18) in each slot ===")
print("%4s %-5s %10s %10s" % ("slot", "guess", "natural", "% of all"))
nat = []
for s in range(POS_LEN):
    idx = [i for i, v in enumerate(poscols[s]) if v >= 18]
    nat.append(idx)
    print("%4d %-5s %10d %9.1f%%" % (s, NAMES[s], len(idx), 100.0 * len(idx) / N))

print("\n=== (b) mean attribute value by natural position (raw 1..100) ===")
print("     " + "".join("%5s" % NAMES[s] for s in range(POS_LEN)))
means = {}
for a in range(ATT_LEN):
    col = attcols[a]
    row = []
    for s in range(POS_LEN):
        idx = nat[s]
        row.append(sum(col[i] for i in idx) / len(idx) if idx else 0.0)
    means[a] = row
    print("a%02d  %s" % (a, "".join("%5.0f" % v for v in row)))

print("\n=== which slot maxes each attribute column (a strong name hint) ===")
for a in range(ATT_LEN):
    row = means[a]
    hi = max(range(POS_LEN), key=lambda s: row[s])
    lo = min(range(POS_LEN), key=lambda s: row[s])
    spread = row[hi] - row[lo]
    print("a%02d  highest in %-4s (%.0f)   lowest in %-4s (%.0f)   spread %5.1f"
          % (a, NAMES[hi], row[hi], NAMES[lo], row[lo], spread))

mk.jdump({"names": NAMES, "natural_counts": [len(x) for x in nat],
          "means": {("a%02d" % a): means[a] for a in range(ATT_LEN)}},
         os.path.join(mk.RESULTS, "11_positions.json"))
print("\nwrote results/11_positions.json")
