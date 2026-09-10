"""Job 02 - one full memory sweep, two analyses.

(A) Attribute-block candidates.
    An FM player's attributes are small integers. If they are stored as a
    contiguous run of 1-byte values, a player record contains a long run of
    bytes that are ALL in 1..20 - and crucially, none are 0. Random memory
    almost never does that: the odds of 25 consecutive random bytes all
    landing in 1..20 are about (20/256)^25 ~= 1e-27. So a long run is a
    near-certain hit, and we do not need to change a value in-game at all.

(B) Name strings.
    Look for "Mills" / "Alex" as UTF-8 and UTF-16LE, to learn whether player
    names are resident and in what encoding.

Both from a single sweep, because the sweep is the expensive part.
"""

import collections
import os
import time

import memkit as mk

MIN_RUN = 22          # report runs of >= this many consecutive bytes in 1..20
NAME_NEEDLES = ["Mills", "Alex", "Alex Mills"]

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))

t0 = time.time()
with mk.Proc(pid) as p:
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    total = sum(r["size"] for r in regions)
    print("sweeping %d private RW regions, %.1f MB" % (len(regions), total / 1048576))

    runs = []                       # (addr, length)
    name_hits = collections.defaultdict(list)
    scanned = 0
    failed = 0

    needles = {}
    for n in NAME_NEEDLES:
        needles[(n, "utf8")] = mk.utf8(n)
        needles[(n, "utf16")] = mk.utf16(n)

    for r in regions:
        base, size = r["base"], r["size"]
        off = 0
        CH = 32 << 20
        while off < size:
            n = min(CH, size - off)
            ov = 0 if off + n >= size else 0x800
            data = p.read(base + off, n + ov)
            if len(data) < n:
                data = p.read_safe(base + off, n + ov)
                failed += 1
            scanned += len(data)
            addr0 = base + off

            for (label, enc), needle in needles.items():
                for i in mk.find_needle(data, needle):
                    if i < n or ov == 0:
                        if len(name_hits[(label, enc)]) < 400:
                            name_hits[(label, enc)].append(addr0 + i)

            for ro, rl in mk.find_runs(data, 1, 20, MIN_RUN):
                if ro < n or ov == 0:
                    runs.append((addr0 + ro, rl))
            off += n

print("sweep done in %.1fs, scanned %.1f MB, %d regions needed page fallback"
      % (time.time() - t0, scanned / 1048576, failed))

# ---------------------------------------------------------------- analysis A
runs.sort()
print("\n=== (A) runs of consecutive bytes all in 1..20, length >= %d ===" % MIN_RUN)
print("total runs: %d" % len(runs))
hist = collections.Counter()
for _, l in runs:
    hist[min(l, 120) // 10 * 10] += 1
for k in sorted(hist):
    print("   len %3d-%3d : %7d" % (k, k + 9, hist[k]))

# Stride detection: if players are an array, run starts are evenly spaced.
print("\n--- gap histogram between consecutive run starts (top 30) ---")
gaps = collections.Counter()
for i in range(1, len(runs)):
    g = runs[i][0] - runs[i - 1][0]
    if 0 < g < 1 << 20:
        gaps[g] += 1
for g, c in gaps.most_common(30):
    print("   gap %8d (0x%06x) : %7d times" % (g, g, c))

mk.jdump({"min_run": MIN_RUN, "count": len(runs),
          "runs": [[a, l] for a, l in runs[:400000]]},
         os.path.join(mk.RESULTS, "02_runs.json"))
print("\nwrote results/02_runs.json")

# Show the longest runs with their bytes - this is where a player record lives.
print("\n--- 40 longest runs, with bytes ---")
with mk.Proc(pid) as p:
    for addr, ln in sorted(runs, key=lambda x: -x[1])[:40]:
        d = p.read(addr - 16, min(ln, 96) + 32)
        print("0x%016x len=%3d  %s" % (addr, ln, " ".join("%02x" % b for b in d[:128])))

# ---------------------------------------------------------------- analysis B
print("\n=== (B) name string hits ===")
for (label, enc), hits in sorted(name_hits.items()):
    print("  %-12s %-6s : %d hits %s"
          % (label, enc, len(hits), ["0x%x" % h for h in hits[:6]]))

with mk.Proc(pid) as p:
    for (label, enc), hits in sorted(name_hits.items()):
        if label != "Alex Mills" or not hits:
            continue
        print("\n  context around first 5 'Alex Mills' (%s) hits:" % enc)
        for h in hits[:5]:
            d = p.read(h - 64, 192)
            print(mk.hexdump(d, h - 64))
            print("  ---")

mk.jdump({k[0] + "/" + k[1]: v for k, v in name_hits.items()},
         os.path.join(mk.RESULTS, "02_names.json"))
print("wrote results/02_names.json")
