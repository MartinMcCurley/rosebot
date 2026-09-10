"""Job 70 - Cole Palmer: is the single figure his value, or a separate asking price?

Cole Palmer, uid 28120042, Paris SG, shows a single £34M with no range.
If +564 is ~34M, the single figure is just a narrow range rounding to one number.
If +564 is something else and 34,000,000 appears elsewhere, that is the asking price.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import memkit as mk
import fm26

PVT_RVA, PSTRIDE, ID_OFF, CONTRACT_PTR = 0x4509828, 968, 660, 816
PALMER = 28120042
ASK = 34_000_000

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    addr = None
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"] and addr is None:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                a = r["base"] + off + i
                if int.from_bytes(p.read(a + ID_OFF, 4) or b"\0" * 4, "little") == PALMER:
                    addr = a
                    break
            off += n
        if addr:
            break
    rec = p.read_safe(addr, PSTRIDE)
    rd = lambda x, n: p.read(x, n)
    nm = fm26.read_name(rd, addr + fm26.OFF_COMMON_NAME) or " ".join(
        x for x in (fm26.read_name(rd, addr + fm26.OFF_FIRST_NAME),
                    fm26.read_name(rd, addr + fm26.OFF_LAST_NAME)) if x)
    val = int.from_bytes(rec[564:568], "little")
    wage = None
    cp = int.from_bytes(rec[CONTRACT_PTR:CONTRACT_PTR + 8], "little")
    con = p.read_safe(cp, 200) if 0x10000000000 < cp < 0x7FF000000000 else b""
    if con:
        wage = int.from_bytes(con[32:36], "little")
    print("%s @ 0x%x" % (nm, addr))
    print("   +564 value : %s   (FM shows a single £34M)" % f"{val:,}")
    print("   wage       : %s   (FM shows £275K p/w)" % (f"{wage:,}" if wage else "-"))
    print("   ratio value/34M : %.4f" % (val / ASK))

    print("\n=== anywhere in his record or one level out holding ~34,000,000 ===")
    hits = []
    def scan(b, lab):
        for o in range(0, len(b) - 3, 4):
            v = int.from_bytes(b[o:o + 4], "little")
            if abs(v - ASK) <= ASK * 0.02:
                hits.append((lab, o, v))
    scan(rec, "player")
    if con:
        scan(con, "contract")
    for o in range(0, PSTRIDE - 7, 8):
        v = int.from_bytes(rec[o:o + 8], "little")
        if 0x10000000000 < v < 0x7FF000000000:
            b = p.read(v, 512)
            if b:
                scan(b, "rec+%d" % o)
    for lab, o, v in hits:
        print("   %-12s +%-4d = %s" % (lab, o, f"{v:,}"))
    if not hits:
        print("   nothing within 2% of 34M anywhere reachable")
