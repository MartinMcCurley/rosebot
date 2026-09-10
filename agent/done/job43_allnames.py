"""Job 43 - find EVERY name field, not just first and surname.

FM distinguishes first name, surname, common/display name ("Vinícius Júnior")
and full name ("Vinícius José Paixão de Oliveira Júnior"). Sweep every pointer
offset in the record through the name chain and report which ones yield text.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import collections, os
import memkit as mk

PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
PROBE = {
    19302146: "Vinicius Jr (should have a short display name)",
    29179241: "Erling Haaland",
    28122642: "Bukayo Saka",
    2002131583: "Alex Mills",
    2000163799: "Nicolas Paz",
    29232937: "Jude Bellingham",
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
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

    def chain(a):
        if not (0x10000000000 < a < 0x7FF000000000):
            return None
        b = int.from_bytes(p.read(a, 8) or b"\0" * 8, "little")
        if not (0x10000000000 < b < 0x7FF000000000):
            return None
        h = p.read(b, 4)
        if len(h) < 4:
            return None
        n = int.from_bytes(h, "little")
        if not (0 < n <= 80):
            return None
        t = p.read(b + 4, n)
        if len(t) < n:
            return None
        try:
            s = t.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return s if s.strip() else None

    found = collections.defaultdict(dict)
    for a in addrs:
        rec = p.read_safe(a, STRIDE)
        uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
        if uid not in PROBE:
            continue
        for o in range(0, STRIDE - 7, 8):
            v = int.from_bytes(rec[o:o + 8], "little")
            t = chain(v)
            if t:
                found[uid][o] = t
        if len(found) == len(PROBE):
            break

    offsets = sorted({o for d in found.values() for o in d})
    print("offsets that resolve to text: %s\n" % offsets)
    for uid, label in PROBE.items():
        if uid not in found:
            continue
        print("%s  (uid %d)" % (label, uid))
        for o in offsets:
            print("    +%-4d %r" % (o, found[uid].get(o)))
        print()
