"""Job 55 - find the in-game date.

Ages pin it down: Mills (b. 12.12.2010) is 21 and Martinez (b. 09.04.2012) is 20,
so today is between 16 Apr and 20 Oct 2032. Dates are packed (year<<16)|day_of_year,
so search that window and look for a value that behaves like a clock rather than
like a contract date (contracts cluster hard on 30 June and 31 December).
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import collections, datetime as dt
import memkit as mk

LO = (2032 << 16) | 100
HI = (2032 << 16) | 300

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    counts = collections.Counter()
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in range(0, len(d) - 3, 4):
                v = int.from_bytes(d[i:i + 4], "little")
                if LO <= v <= HI:
                    counts[v] += 1
            off += n
    print("distinct packed 2032 dates in window: %d\n" % len(counts))
    print("%-12s %-12s %8s" % ("packed", "date", "count"))
    for v, c in sorted(counts.items()):
        doy = v & 0xFFFF
        try:
            d0 = dt.date(2032, 1, 1) + dt.timedelta(days=doy - 1)
        except Exception:
            continue
        if c >= 3:
            flag = ""
            if (d0.month, d0.day) in ((6, 30), (12, 31), (1, 1), (7, 1)):
                flag = "  <- contract-season date, ignore"
            print("%-12d %-12s %8d%s" % (v, d0, c, flag))
