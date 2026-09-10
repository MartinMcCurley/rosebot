"""Job 64 - is +564 the value? Test against every player we have a figure for."""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import statistics
import memkit as mk

PVT_RVA, PSTRIDE, ID_OFF, CA_OFF = 0x4509828, 968, 660, 612
V = 564
GROUND = {
    2000190299: ("Elyh Harrison", "range", 550_000, 900_000),
    29216094:   ("Festy Ebosele", "range", 16_500_000, 19_500_000),
    2002042589: ("Kai Rooney",    "range", 2_500_000, 3_700_000),
    2002131583: ("Alex Mills",    "GS value", 32_566_530, 88_199_980),
    2002133839: ("Wouter Smit",   "GS value", 23_992_000, 60_785_460),
}

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    needle = (gp["base"] + PVT_RVA).to_bytes(8, "little")
    vals, cas = [], []
    hit = {}
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                a = r["base"] + off + i
                rec = p.read_safe(a, PSTRIDE)
                uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
                v = int.from_bytes(rec[V:V + 4], "little")
                ca = int.from_bytes(rec[CA_OFF:CA_OFF + 2], "little")
                vals.append(v); cas.append(ca)
                if uid in GROUND:
                    hit[uid] = (v, ca)
            off += n

    print("=== +564 against known figures ===")
    for uid, (nm, kind, a, b) in GROUND.items():
        if uid not in hit:
            continue
        v, ca = hit[uid]
        if kind == "range":
            note = "inside" if a <= v <= b else ("BELOW" if v < a else "ABOVE")
            print("  %-16s +564 = %-14s   FM shows %s - %s   -> %s"
                  % (nm, f"{v:,}", f"{a:,}", f"{b:,}", note))
        else:
            print("  %-16s +564 = %-14s   GS value %-14s sale %-14s  ratio %.3f"
                  % (nm, f"{v:,}", f"{a:,}", f"{b:,}", v / a if a else 0))

    print("\n=== does +564 behave like a value across the population? ===")
    pairs = [(c, v) for c, v in zip(cas, vals) if 0 < c < 250 and 0 < v < 500_000_000]
    print("players with both CA and a +564 figure: %d" % len(pairs))
    buckets = {}
    for c, v in pairs:
        buckets.setdefault(c // 10 * 10, []).append(v)
    print("%6s %8s %16s" % ("CA", "n", "median +564"))
    for k in sorted(buckets):
        if len(buckets[k]) >= 30:
            print("%6d %8d %16s" % (k, len(buckets[k]), f"{int(statistics.median(buckets[k])):,}"))
    zero = sum(1 for v in vals if v == 0)
    print("\nplayers with +564 == 0: %d of %d" % (zero, len(vals)))
