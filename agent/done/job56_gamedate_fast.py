"""Job 56 - the same date hunt, done at C speed.

2032 packed dates all end with the bytes f0 07 (0x07F0 = 2032) in the high half,
so find that 2-byte pattern with bytes.find and check the low half, instead of
walking a billion 4-byte windows in Python.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import collections, datetime as dt
import memkit as mk

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    counts = collections.Counter()
    where = collections.defaultdict(list)
    needle = b"\xf0\x07"
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            i = d.find(needle)
            while i != -1:
                if i >= 2 and (i - 2) % 4 == 0:
                    doy = int.from_bytes(d[i - 2:i], "little")
                    if 1 <= doy <= 366:
                        counts[doy] += 1
                        if len(where[doy]) < 4:
                            where[doy].append(a0 + i - 2)
                i = d.find(needle, i + 1)
            off += n

    print("distinct 2032 day-of-year values found: %d\n" % len(counts))
    print("%-6s %-12s %8s   %s" % ("doy", "date", "count", "example addresses"))
    for doy, c in sorted(counts.items(), key=lambda kv: -kv[1])[:26]:
        d0 = dt.date(2032, 1, 1) + dt.timedelta(days=doy - 1)
        flag = ""
        if (d0.month, d0.day) in ((6, 30), (12, 31), (1, 1), (7, 1), (1, 31), (8, 31)):
            flag = "  <- window/contract boundary"
        print("%-6d %-12s %8d   %s%s" % (doy, d0, c,
              ["0x%x" % a for a in where[doy][:3]], flag))

    print("\n=== plausible 'today' (16 Apr - 20 Oct 2032, from player ages) ===")
    for doy, c in sorted(counts.items()):
        d0 = dt.date(2032, 1, 1) + dt.timedelta(days=doy - 1)
        if dt.date(2032, 4, 16) <= d0 <= dt.date(2032, 10, 20) and 1 <= c <= 4000:
            if (d0.month, d0.day) in ((6, 30), (7, 1)):
                continue
            print("   %s  count %-6d  %s" % (d0, c, ["0x%x" % a for a in where[doy][:3]]))
