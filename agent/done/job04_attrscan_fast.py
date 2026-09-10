"""Job 04 - fast multi-hypothesis attribute-block scan.

Regex-based (C speed, no numpy). Tests three storage hypotheses at once:

  H1  contiguous uint8, each 1..20          -> "0e 10 05 09 ..."
  H2  uint16 LE array, each 1..20           -> "0e 00 10 00 05 00 ..."
  H3  contiguous uint8 on a 0..200 scale    -> attributes stored x10

For each hypothesis: how many runs, how long, and - the important one - the
GAP between consecutive run starts. If players are a fixed-size array or a
uniformly-sized allocation, that gap is the player record size, and it hands
us every player at once instead of one attribute.
"""

import collections
import os
import time

import memkit as mk

HYPS = [
    ("H1_u8_1_20",   1,  20, 22, 1),
    ("H2_u16_1_20",  1,  20, 18, 2),
    ("H3_u8_1_200", 21, 200, 30, 1),   # 21..200 so it can't just re-find H1
]

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))

with mk.Proc(pid) as p:
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    regions.sort(key=lambda r: -r["size"])
    total = sum(r["size"] for r in regions)
    print("%d private RW regions, %.1f MB total" % (len(regions), total / 1048576))
    print("largest arenas:", ["0x%x/%.0fMB" % (r["base"], r["size"] / 1048576)
                              for r in regions[:6]])

    results = {name: [] for name, _, _, _, _ in HYPS}
    t0 = time.time()
    scanned = 0
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            ov = 0 if off + n >= r["size"] else 0x400
            data = p.read(r["base"] + off, n + ov)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n + ov)
            scanned += len(data)
            a0 = r["base"] + off
            for name, lo, hi, ml, stride in HYPS:
                for ro, rl in mk.find_runs(data, lo, hi, ml, stride=stride):
                    if ro < n:
                        results[name].append((a0 + ro, rl))
            off += n
    print("swept %.1f MB in %.1fs\n" % (scanned / 1048576, time.time() - t0))

    for name, lo, hi, ml, stride in HYPS:
        runs = sorted(results[name])
        print("=" * 70)
        print("%s : bytes in %d..%d, stride %d, min %d elements -> %d runs"
              % (name, lo, hi, stride, ml, len(runs)))
        if not runs:
            continue

        hist = collections.Counter(min(l, 200) // 10 * 10 for _, l in runs)
        print("  length histogram:")
        for k in sorted(hist):
            print("     %3d-%3d : %7d" % (k, k + 9, hist[k]))

        gaps = collections.Counter()
        for i in range(1, len(runs)):
            g = runs[i][0] - runs[i - 1][0]
            if 0 < g < (1 << 18):
                gaps[g] += 1
        print("  top gaps between consecutive run starts:")
        for g, c in gaps.most_common(20):
            print("     gap %7d (0x%05x) x %6d" % (g, g, c))

        # Which arena holds them?
        byreg = collections.Counter()
        for a, _ in runs:
            for r in regions:
                if r["base"] <= a < r["base"] + r["size"]:
                    byreg[r["base"]] += 1
                    break
        print("  arenas holding these runs (top 8):")
        for b, c in byreg.most_common(8):
            print("     0x%016x : %7d runs" % (b, c))

        print("  10 longest runs:")
        for a, l in sorted(runs, key=lambda x: -x[1])[:10]:
            d = p.read(a, min(l * stride, 80))
            print("     0x%016x len=%3d  %s" % (a, l, " ".join("%02x" % b for b in d)))

        mk.jdump({"hyp": name, "lo": lo, "hi": hi, "stride": stride,
                  "count": len(runs), "runs": [[a, l] for a, l in runs[:300000]]},
                 os.path.join(mk.RESULTS, "04_%s.json" % name))
        print("  wrote results/04_%s.json" % name)
