"""Job 40 - assumption-free: walk out from Mills' record and look for ANY text.

Every previous name attempt searched for something I had already guessed the
shape of. This one guesses nothing: follow every pointer out of his record two
levels deep and print any readable text found, whatever form it takes.

If his name is reachable from his record at all, this finds it.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import re, os
import memkit as mk

PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
MILLS = 2002131583
WANT = re.compile(r"(Mills|Alex)")
ASCII = re.compile(rb"[\x20-\x7e]{3,}")
UTF16 = re.compile(rb"(?:[\x20-\x7e]\x00){3,}")

def texts(blob):
    out = []
    for m in ASCII.finditer(blob):
        out.append((m.start(), m.group().decode("ascii", "replace"), "a"))
    for m in UTF16.finditer(blob):
        out.append((m.start(), m.group().decode("utf-16-le", "replace"), "w"))
    return out

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    mills = None
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"] and mills is None:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                a = r["base"] + off + i
                if int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little") == MILLS:
                    mills = a
                    break
            off += n
        if mills:
            break
    print("Mills record @ 0x%x\n" % mills)
    rec = p.read_safe(mills, STRIDE)

    def ptrs(blob):
        out = []
        for o in range(0, len(blob) - 7, 8):
            v = int.from_bytes(blob[o:o + 8], "little")
            if 0x10000000000 < v < 0x7FF000000000:
                out.append((o, v))
        return out

    lvl1 = ptrs(rec)
    print("=== level 1: %d pointers out of the record ===" % len(lvl1))
    hits = []
    seen = set()
    for o, v in lvl1:
        blk = p.read(v, 512)
        if not blk:
            continue
        for off, t, kind in texts(blk):
            if len(t) >= 3 and not t.strip("\x00 ").isdigit():
                hits.append(("L1", o, v, off, t, kind))
    for h in hits[:40]:
        print("  +%3d -> 0x%x  +%d  %s %r" % (h[1], h[2], h[3], h[5], h[4]))
    if not hits:
        print("  no readable text behind any level-1 pointer")

    print("\n=== level 2 ===")
    found2 = []
    for o, v in lvl1:
        blk = p.read(v, 512)
        if not blk:
            continue
        for o2, v2 in ptrs(blk):
            if v2 in seen:
                continue
            seen.add(v2)
            b2 = p.read(v2, 512)
            if not b2:
                continue
            for off, t, kind in texts(b2):
                if WANT.search(t):
                    found2.append((o, v, o2, v2, off, t, kind))
    if found2:
        for f in found2[:30]:
            print("  rec+%3d -> 0x%x  +%3d -> 0x%x  +%d  %s  %r"
                  % (f[0], f[1], f[2], f[3], f[4], f[6], f[5]))
    else:
        print("  nothing matching 'Mills' or 'Alex' two levels out")
        allt = []
        for o, v in lvl1[:40]:
            blk = p.read(v, 512)
            if not blk:
                continue
            for o2, v2 in ptrs(blk)[:24]:
                b2 = p.read(v2, 256)
                if not b2:
                    continue
                for off, t, kind in texts(b2):
                    if len(t) >= 4:
                        allt.append((v2, t, kind))
        print("\n  any text at all, two levels out (first 30):")
        for a, t, k in allt[:30]:
            print("     0x%x %s %r" % (a, k, t))
