"""Job 68 - the asking price.

Dylan Ferguson shows a single figure, 425,000, where everyone else shows a range.
His stored value is 428,902 - so 425,000 is NOT the value, it is a separate
number the club has set. Find it in his record, then confirm the same offset is
empty for players who show a range.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import memkit as mk
import fm26

PVT_RVA, PSTRIDE, ID_OFF, CONTRACT_PTR = 0x4509828, 968, 660, 816
ASKING = 425_000
TARGET = "Dylan Ferguson"
CONTROLS = ["Matthijs de Ligt", "Elyh Harrison", "Mattia Viti", "Stefan Bajčetić"]

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    rd = lambda a, n: p.read(a, n)
    got = {}
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                a = r["base"] + off + i
                f = fm26.read_name(rd, a + fm26.OFF_FIRST_NAME)
                l = fm26.read_name(rd, a + fm26.OFF_LAST_NAME)
                c = fm26.read_name(rd, a + fm26.OFF_COMMON_NAME)
                nm = c or " ".join(x for x in (f, l) if x)
                if (nm == TARGET or nm in CONTROLS) and nm not in got:
                    got[nm] = a
            off += n
    print("found: %s\n" % list(got))
    if TARGET not in got:
        raise SystemExit("target not found")

    def blobs(a):
        rec = p.read_safe(a, PSTRIDE)
        out = {"player": rec}
        cp = int.from_bytes(rec[CONTRACT_PTR:CONTRACT_PTR + 8], "little")
        if 0x10000000000 < cp < 0x7FF000000000:
            out["contract"] = p.read_safe(cp, 200)
        for o in range(0, PSTRIDE - 7, 8):
            v = int.from_bytes(rec[o:o + 8], "little")
            if 0x10000000000 < v < 0x7FF000000000:
                b = p.read(v, 512)
                if b:
                    out["rec+%d" % o] = b
        return out

    tb = blobs(got[TARGET])
    cbs = {nm: blobs(a) for nm, a in got.items() if nm != TARGET}

    print("=== offsets in %s holding exactly %s ===" % (TARGET, f"{ASKING:,}"))
    hits = []
    for where, b in tb.items():
        for o in range(0, len(b) - 3, 4):
            v = int.from_bytes(b[o:o + 4], "little")
            if abs(v - ASKING) <= 500:
                hits.append((where, o, v))
    for where, o, v in hits:
        others = []
        for nm, cb in cbs.items():
            bb = cb.get(where)
            ov = int.from_bytes(bb[o:o + 4], "little") if bb and len(bb) >= o + 4 else None
            others.append("%s=%s" % (nm.split()[-1], f"{ov:,}" if ov is not None else "-"))
        print("   %-12s +%-4d = %-12s   controls: %s" % (where, o, f"{v:,}", ", ".join(others)))
    if not hits:
        print("   not found - the asking price may live behind a transfer-status object")

    print("\n=== for reference, value (+564) for each ===")
    for nm, a in got.items():
        rec = p.read_safe(a, PSTRIDE)
        print("   %-24s value %s" % (nm, f"{int.from_bytes(rec[564:568], 'little'):,}"))
