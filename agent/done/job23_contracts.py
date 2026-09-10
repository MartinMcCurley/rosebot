"""Job 23 - find the contract objects and Mills' wage / value.

Ground truth from Genie Scout:
  Alex Mills  uid 2002131583  wage 27,500/wk  value 32,566,530  sale 88,199,980  expires 30.06.2036
  Wouter Smit uid 2002133839  wage 42,300/wk  value 23,992,000  sale 60,785,460  expires 30.06.2035

Two questions: are those numbers stored at all (or computed for display), and
which object holds them.
"""
import collections, json, os, time
import memkit as mk

TARGETS = ["db::CONTRACT", "db::FULL_CONTRACT", "db::BASIC_CONTRACT", "db::LOAN_CONTRACT",
           "db::B_CLUB_CONTRACT", "db::CLUB", "db::AGENT", "db::CITY",
           "db::RETIRED_PERSON_NAME_STRINGS", "db::RETIRED_PERSON_NAME_POINTERS"]
WANT = {27500: "Mills wage", 42300: "Smit wage",
        32566530: "Mills value", 23992000: "Smit value",
        88199980: "Mills sale value", 60785460: "Smit sale value",
        16000: "Martinez wage", 13320: "Ferreira wage", 9670: "Robinson wage"}

def demangle(nm):
    s = nm[4:].rstrip("@")
    p = [x for x in s.split("@") if x]
    return "::".join(reversed(p)) if p else nm

pid, exe = mk.find_fm()
rtti = json.load(open(os.path.join(mk.RESULTS, "03_rtti.json"), encoding="utf-8"))
old_base = int(rtti["module_base"])
names = {int(a, 16): v for a, v in rtti["names"].items()}

with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]
    img = [r for r in p.regions(types=(mk.MEM_IMAGE,)) if base <= r["base"] < base + size]
    blobs = [(r["base"], p.read_safe(r["base"], r["size"])) for r in img]

    def smod(needle, align=1):
        out = []
        for b, data in blobs:
            for i in mk.find_needle(data, needle, align=align):
                out.append(b + i)
        return out

    def mread(a, n):
        for b, data in blobs:
            if b <= a and a + n <= b + len(data):
                return data[a - b: a - b + n]
        return p.read(a, n)

    want = {}
    for addr, mang in names.items():
        d = demangle(mang)
        if d in TARGETS:
            want.setdefault(d, []).append(base + (addr - old_base))

    vt = {}
    for nm, tds in sorted(want.items()):
        found = []
        for tdn in tds:
            rva = (tdn - 16) - base
            for c12 in smod(rva.to_bytes(4, "little"), align=4):
                col = c12 - 12
                h = mread(col, 24)
                if len(h) < 24 or int.from_bytes(h[0:4], "little") not in (0, 1):
                    continue
                if int.from_bytes(h[12:16], "little") != rva:
                    continue
                for hol in smod(col.to_bytes(8, "little"), align=8):
                    found.append(hol + 8)
        vt[nm] = sorted(set(found))
        print("%-36s -> %d vtable(s)" % (nm, len(vt[nm])))

    # ---- one sweep: instances of every vtable + every wanted literal value
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    vmap = {}
    for nm, vs in vt.items():
        for v in vs:
            vmap[v.to_bytes(8, "little")] = (nm, v)
    valmap = {}
    for val, lab in WANT.items():
        valmap[val.to_bytes(4, "little")] = (val, lab)

    inst = collections.defaultdict(list)
    vhits = collections.defaultdict(list)
    t0 = time.time()
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for nd, (nm, v) in vmap.items():
                for i in mk.find_needle(data, nd, align=8):
                    if len(inst[(nm, v)]) < 300000:
                        inst[(nm, v)].append(a0 + i)
            for nd, (val, lab) in valmap.items():
                for i in mk.find_needle(data, nd, align=4):
                    if len(vhits[lab]) < 4000:
                        vhits[lab].append(a0 + i)
            off += n
    print("\nswept in %.1fs\n" % (time.time() - t0))

    print("=== instance counts ===")
    ranges = []
    for (nm, v), addrs in sorted(inst.items(), key=lambda kv: -len(kv[1])):
        if not addrs:
            continue
        addrs.sort()
        gaps = collections.Counter(addrs[i] - addrs[i - 1] for i in range(1, len(addrs))
                                   if 0 < addrs[i] - addrs[i - 1] < (1 << 18))
        top = gaps.most_common(3)
        print("  %-34s vt 0x%x : %7d instances  gaps %s" % (nm, v, len(addrs), top))
        if top:
            ranges.append((nm, v, addrs, top[0][0]))

    print("\n=== literal value hits ===")
    for lab, hs in sorted(vhits.items()):
        print("  %-18s %5d hits  %s" % (lab, len(hs), ["0x%x" % h for h in hs[:5]]))

    # ---- do any of Mills' wage hits sit inside a contract instance?
    print("\n=== is a wage hit inside a known object? ===")
    for lab in ("Mills wage", "Smit wage", "Mills value"):
        for h in vhits.get(lab, [])[:600]:
            for nm, v, addrs, stride in ranges:
                import bisect
                i = bisect.bisect_right(addrs, h) - 1
                if 0 <= i < len(addrs) and 0 <= h - addrs[i] < stride:
                    print("  %-12s 0x%x  ->  %s instance at 0x%x, offset +%d"
                          % (lab, h, nm, addrs[i], h - addrs[i]))
                    break

    mk.jdump({"vtables": {k: ["0x%x" % x for x in v] for k, v in vt.items()},
              "counts": {"%s@0x%x" % k: len(v) for k, v in inst.items()},
              "value_hits": {k: ["0x%x" % a for a in v[:2000]] for k, v in vhits.items()}},
             os.path.join(mk.RESULTS, "23_contracts.json"))
    print("\nwrote results/23_contracts.json")
