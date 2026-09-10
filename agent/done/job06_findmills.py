"""Job 06 - locate Alex Mills by his attribute multiset.

Known values from the FM UI (36 visible attributes):

  Technical   Crossing 8, Dribbling 10, Finishing 7, First Touch 12, Heading 13,
              Long Shots 9, Marking 15, Passing 12, Tackling 13, Technique 12
  Set pieces  Corners 3, Free Kicks 1, Long Throws 4, Penalties 8
  Mental      Aggression 16, Anticipation 17, Bravery 14, Composure 14,
              Concentration 18, Decisions 16, Determination 17, Flair 11,
              Leadership 6, Off The Ball 9, Positioning 16, Teamwork 16,
              Vision 13, Work Rate 15
  Physical    Acceleration 14, Agility 14, Balance 16, Jumping 12,
              Natural Fitness 17, Pace 16, Stamina 15, Strength 16

We do not know FM's internal ordering, so we score by multiset overlap inside a
sliding window rather than matching a fixed byte string. A window scoring 30+/36
is not a coincidence - it is him.
"""

import collections
import os
import time

import memkit as mk

VALS = [8, 10, 7, 12, 13, 9, 15, 12, 13, 12,
        3, 1, 4, 8,
        16, 17, 14, 14, 18, 16, 17, 11, 6, 9, 16, 16, 13, 15,
        14, 14, 16, 12, 17, 16, 15, 16]
TARGET = collections.Counter(VALS)
N = len(VALS)
RARE = {1, 3, 4, 6}          # values that are rare in an attribute block
MINSCORE = 24

print("target multiset (%d values): %s" % (N, sorted(TARGET.items())))

def score_window(cnt):
    return sum(min(cnt[v], TARGET[v]) for v in TARGET)

def scan_run(data, off, length, addr, scale10=False):
    """Best multiset overlap for any N..N+24 window inside this run."""
    seg = data[off:off + length]
    if scale10:
        seg = bytes(min(20, max(1, round(b / 10.0))) for b in seg)
    best = None
    for W in (N, N + 6, N + 12, N + 20):
        if len(seg) < W:
            continue
        cnt = collections.Counter(seg[:W])
        s = score_window(cnt)
        if best is None or s > best[0]:
            best = (s, 0, W)
        for i in range(1, len(seg) - W + 1):
            out_b, in_b = seg[i - 1], seg[i + W - 1]
            cnt[out_b] -= 1
            cnt[in_b] += 1
            s = score_window(cnt)
            if s > best[0]:
                best = (s, i, W)
    return best

pid, exe = mk.find_fm()
print("attached to %s (pid %d)\n" % (exe, pid))

with mk.Proc(pid) as p:
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    print("scanning %d private RW regions" % len(regions))
    t0 = time.time()
    hits = []          # (score, addr_of_window, window_bytes, run_addr, run_len, mode)
    nruns = 0
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            ov = 0 if off + n >= r["size"] else 0x400
            data = p.read(r["base"] + off, n + ov)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n + ov)
            a0 = r["base"] + off

            for ro, rl in mk.find_runs(data, 1, 20, N):
                if ro >= n:
                    continue
                nruns += 1
                b = scan_run(data, ro, rl, a0 + ro)
                if b and b[0] >= MINSCORE:
                    s, i, W = b
                    wa = a0 + ro + i
                    hits.append((s, wa, data[ro + i: ro + i + W], a0 + ro, rl, "u8"))

            # scale-x10 hypothesis: attributes stored on a 0..200 scale
            for ro, rl in mk.find_runs(data, 10, 200, N):
                if ro >= n or rl > 400:
                    continue
                b = scan_run(data, ro, rl, a0 + ro, scale10=True)
                if b and b[0] >= N - 4:
                    s, i, W = b
                    wa = a0 + ro + i
                    hits.append((s, wa, data[ro + i: ro + i + W], a0 + ro, rl, "x10"))
            off += n

    print("swept in %.1fs, examined %d runs of >=%d\n" % (time.time() - t0, nruns, N))

    hits.sort(key=lambda h: -h[0])
    print("=== %d windows scoring >= %d / %d ===" % (len(hits), MINSCORE, N))
    seen = set()
    shown = 0
    for s, wa, win, ra, rl, mode in hits:
        key = wa >> 6
        if key in seen:
            continue
        seen.add(key)
        shown += 1
        if shown > 25:
            break
        got = collections.Counter(win)
        missing = sorted((TARGET - got).elements())
        extra = sorted((got - TARGET).elements())
        print("\n---- score %d/%d  mode=%s  window @ 0x%016x  (run 0x%x len %d) ----"
              % (s, N, mode, wa, ra, rl))
        print("   bytes  : %s" % " ".join("%2d" % b for b in win))
        print("   missing: %s" % missing)
        print("   extra  : %s" % extra)
        print("   has all rare lows (1,3,4,6): %s" % RARE.issubset(set(win)))

    if hits:
        top = hits[0]
        print("\n\n=== context dump around best hit (score %d) ===" % top[0])
        lo = (top[1] - 256) & ~0xF
        print(mk.hexdump(p.read_safe(lo, 1024), lo))

    mk.jdump({"target": VALS, "min_score": MINSCORE,
              "hits": [{"score": s, "addr": "0x%x" % wa, "window": list(w),
                        "run": "0x%x" % ra, "run_len": rl, "mode": m}
                       for s, wa, w, ra, rl, m in hits[:5000]]},
             os.path.join(mk.RESULTS, "06_mills.json"))
    print("\nwrote results/06_mills.json")
