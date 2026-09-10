"""Job 03b - find Alex Mills via his date of birth, 12 Dec 2010.

A DOB is a far better anchor than an attribute value: it is a wide, rare
number rather than a byte that appears everywhere. We try every encoding FM
plausibly uses, then keep only the hits that ALSO have a run of 1..20 bytes
nearby - because "a 12/12/2010 date sitting next to a block of attribute-shaped
bytes" is, for practical purposes, a player record.
"""

import collections
import datetime as dt
import os
import time

import memkit as mk

DOB = dt.date(2010, 12, 12)
ACC, PACE = 14, 16          # known: acceleration 14, pace 16

enc = {}
enc["days_since_1970"] = (DOB - dt.date(1970, 1, 1)).days
enc["days_since_1900"] = (DOB - dt.date(1900, 1, 1)).days
enc["excel_serial"] = (DOB - dt.date(1899, 12, 30)).days
enc["days_since_1600"] = (DOB - dt.date(1600, 1, 1)).days
enc["unix_seconds"] = int(dt.datetime(2010, 12, 12).timestamp())
print("date encodings tried:")
for k, v in enc.items():
    print("   %-18s %10d  (0x%08x)" % (k, v, v & 0xFFFFFFFF))

needles = {}
for k, v in enc.items():
    if 0 < v < 2**32:
        needles["u32:" + k] = (v & 0xFFFFFFFF).to_bytes(4, "little")
# packed day/month/year combinations
needles["b:dd mm yyyy16"] = bytes([12, 12]) + (2010).to_bytes(2, "little")
needles["b:yyyy16 mm dd"] = (2010).to_bytes(2, "little") + bytes([12, 12])
needles["b:dd16 mm16 yy16"] = (12).to_bytes(2, "little") * 2 + (2010).to_bytes(2, "little")
needles["u32 d,m,y"] = (12).to_bytes(4, "little") * 2 + (2010).to_bytes(4, "little")

pid, exe = mk.find_fm()
print("\nattached to %s (pid %d)" % (exe, pid))

with mk.Proc(pid) as p:
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    print("scanning %d private RW regions..." % len(regions))

    hits = collections.defaultdict(list)
    runs_by_chunk = []
    t0 = time.time()
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            ov = 0 if off + n >= r["size"] else 0x400
            data = p.read(r["base"] + off, n + ov)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n + ov)
            a0 = r["base"] + off
            for label, needle in needles.items():
                for i in mk.find_needle(data, needle):
                    if i < n and len(hits[label]) < 60000:
                        hits[label].append(a0 + i)
            for ro, rl in mk.find_runs(data, 1, 20, 20):
                if ro < n:
                    runs_by_chunk.append((a0 + ro, rl))
            off += n
    print("swept in %.1fs" % (time.time() - t0))

    runs = sorted(runs_by_chunk)
    run_starts = [a for a, _ in runs]
    import bisect

    def near_run(addr, window=768):
        i = bisect.bisect_left(run_starts, addr - window)
        out = []
        while i < len(run_starts) and run_starts[i] <= addr + window:
            out.append((run_starts[i], runs[i][1]))
            i += 1
        return out

    print("\n=== DOB candidate hits ===")
    scored = []
    for label, hs in sorted(hits.items()):
        withrun = [h for h in hs if near_run(h)]
        print("  %-20s %7d hits, %6d of them near an attribute run"
              % (label, len(hs), len(withrun)))
        for h in withrun:
            scored.append((label, h))

    print("\n=== hits that are near an attribute run AND contain 14 and 16 ===")
    best = []
    for label, h in scored:
        blk = p.read(h - 512, 1024)
        if len(blk) < 1024:
            continue
        for ra, rl in near_run(h):
            seg = p.read(ra, min(rl, 128))
            if ACC in seg and PACE in seg:
                best.append((label, h, ra, rl, seg))
                break
    print("candidates: %d" % len(best))

    seen = set()
    shown = 0
    for label, h, ra, rl, seg in best:
        if ra in seen:
            continue
        seen.add(ra)
        shown += 1
        if shown > 12:
            break
        print("\n---------- candidate %d ----------" % shown)
        print("  dob encoding : %s   dob field @ 0x%x" % (label, h))
        print("  attr run     : 0x%016x len=%d  (run starts %+d from dob field)"
              % (ra, rl, ra - h))
        print("  run bytes    : %s" % " ".join("%02d" % b for b in seg))
        lo = min(h, ra) - 256
        print(mk.hexdump(p.read_safe(lo, 768), lo))

    mk.jdump({"encodings": enc,
              "hits": {k: ["0x%x" % a for a in v[:5000]] for k, v in hits.items()},
              "best": [{"enc": l, "dob_addr": "0x%x" % h, "run_addr": "0x%x" % ra,
                        "run_len": rl, "run": list(seg)} for l, h, ra, rl, seg in best[:2000]]},
             os.path.join(mk.RESULTS, "03b_dob.json"))
    print("\nwrote results/03b_dob.json")
