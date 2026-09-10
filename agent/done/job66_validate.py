"""Job 66 - validate +564 against twelve more players, and learn the range rule."""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import sys as _s
_s.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF, CA_OFF = 0x4509828, 968, 660, 612
V = 564
SHOWN = {
    "Hákon Rafn Valdimarsson": (22_000_000, 26_000_000),
    "Darlington Osuchukwu":    (100_000, 700_000),
    "Elyh Harrison":           (550_000, 900_000),
    "Sławomir Abramowicz":     (34_000_000, 38_000_000),
    "Matthijs de Ligt":        (11_000_000, 12_500_000),
    "Harley Emsden-James":     (95_000, 550_000),
    "Mattia Viti":             (13_500_000, 14_500_000),
    "Jesse Kendrew":           (35_000, 240_000),
    "Jayden Ngwashi":          (9_800_000, 12_500_000),
    "Dylan Ferguson":          (425_000, 425_000),
    "Stefan Bajčetić":         (37_000_000, 47_000_000),
    "Pablo Capellino":         (500, 3_000),
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    import fm26
    rd = lambda a, n: p.read(a, n)
    found = {}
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
                if nm in SHOWN and nm not in found:
                    rec = p.read_safe(a, PSTRIDE)
                    found[nm] = (int.from_bytes(rec[V:V + 4], "little"),
                                 int.from_bytes(rec[CA_OFF:CA_OFF + 2], "little"))
            off += n

    print("%-26s %14s %14s %14s  %s" % ("player", "+564", "shown low", "shown high", "verdict"))
    inside = 0
    ratios = []
    for nm, (lo, hi) in SHOWN.items():
        if nm not in found:
            print("%-26s %14s" % (nm, "NOT FOUND"))
            continue
        v, ca = found[nm]
        ok = lo * 0.97 <= v <= hi * 1.03
        inside += ok
        ratios.append((v / lo if lo else 0, v / hi if hi else 0, nm, v, lo, hi))
        print("%-26s %14s %14s %14s  %s (CA %d)"
              % (nm, f"{v:,}", f"{lo:,}", f"{hi:,}", "inside" if ok else "OUTSIDE", ca))
    print("\n%d of %d land inside the displayed range" % (inside, len(found)))

    print("\n=== where does the stored value sit within the shown range? ===")
    for rl, rh, nm, v, lo, hi in sorted(ratios, key=lambda x: -x[3]):
        if hi > lo:
            pos = (v - lo) / (hi - lo)
            print("   %-26s %5.0f%% of the way up the range   (low=v/%.2f  high=v*%.2f)"
                  % (nm, pos * 100, v / lo if lo else 0, hi / v if v else 0))
        else:
            print("   %-26s single figure shown" % nm)
