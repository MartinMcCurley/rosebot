"""Job 97 - do all four HUMAN_NON_PLAYER vtables need scanning, or just one?

If they are the sub-object vtables of one multiply-inherited class, every
instance still BEGINS with the primary vtable, and scanning for that alone
finds them all - which halves the cost of attach's sweep.
"""
import sys, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, fm26

r = engine.Rose()
print("attach:", r.attach())
h = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, r.pid)

per = {}
for rva in engine.Rose.HUMAN_VT_RVAS:
    t0 = time.time()
    f = r._sweep(h, {"m": ((r.module_base + rva).to_bytes(8, "little"), 8, None)})
    per[rva] = f["m"]
    named = []
    for a in f["m"]:
        first = fm26.read_name(lambda x, n: r._read(h, x, n), a + fm26.OFF_M_FIRST_NAME)
        last = fm26.read_name(lambda x, n: r._read(h, x, n), a + fm26.OFF_M_LAST_NAME)
        nm = " ".join(x for x in (first, last) if x)
        if nm:
            cp = int.from_bytes(r._read(h, a + fm26.OFF_M_CONTRACT, 8) or b"\0"*8, "little")
            team = int.from_bytes(r._read(h, cp + fm26.OFF_MC_TEAM, 8) or b"\0"*8, "little") if 0x10000000000 < cp < 0x7FF000000000 else 0
            named.append((nm, "0x%x" % team if team else None))
    print("\nvtable rva 0x%x  %.1fs  %d instances" % (rva, time.time() - t0, len(f["m"])))
    for nm, t in named:
        print("     %-24s team=%s" % (nm, t))

# how expensive is a sweep as a function of needle count?
for k in (1, 2, 3):
    nd = {i: ((r.module_base + engine.Rose.HUMAN_VT_RVAS[i]).to_bytes(8, "little"), 8, None)
          for i in range(k)}
    t0 = time.time(); r._sweep(h, nd); print("\nsweep with %d needle(s): %.1fs" % (k, time.time() - t0))
engine.k32.CloseHandle(h)
