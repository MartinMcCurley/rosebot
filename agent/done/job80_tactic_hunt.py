"""Job 80 - find the selected tactic (formation + roles) in memory.

Method (same RTTI chain as job05):
  TypeDescriptor = name_addr - 16 -> COL -> vtable -> heap scan for instances.

Targets are the tactic classes that DO carry RTTI.  TACTICS_CREATOR itself has
no type descriptor (non-polymorphic), but MANAGED_ARRAY<TACTICS_CREATOR> and
DYNAMIC_ARRAY<TACTICS_CREATOR*> do, so their instances give us the creator
objects indirectly.

Also: locate Rose Bot's db::TEAM and dump 512 bytes so we can look for a
pointer into any of the tactic instance sets.
"""
import collections, json, os, sys, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import memkit as mk

TARGETS = [
    "TACTIC_INFO@simatch@@",
    "GAME_TACTIC_INFO@@",
    "TACTICAL_ROLE@simatchshared@@",
    "TACTIC_EDIT_SESSION@@",
    "TACTIC_SERVER@@",
    "TACTICS_MANAGER@@",
    "?$MANAGED_ARRAY@VTACTICS_CREATOR@simatch@@@sicore@@",
    "?$DYNAMIC_ARRAY@PEAVTACTICS_CREATOR@simatch@@@sicore@@",
    "PREPARED_TACTICS_CREATOR_ARRAY@simatch@@",
    "TACTICS_CREATOR_ARRAY@simatch@@",
]

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))
rtti = json.load(open(os.path.join(mk.RESULTS, "03_rtti.json"), encoding="utf-8"))
old_base = int(rtti["module_base"])
names = {int(a, 16): v for a, v in rtti["names"].items()}

with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]
    print("game_plugin.dll @ 0x%x  (rtti captured at 0x%x)" % (base, old_base))

    want = {}
    for addr, mang in names.items():
        core = mang[4:]
        for t in TARGETS:
            if core == t:
                want.setdefault(t, []).append(base + (addr - old_base))
    for t in TARGETS:
        if t not in want:
            print("   MISSING rtti:", t)

    img = [r for r in p.regions(types=(mk.MEM_IMAGE,)) if base <= r["base"] < base + size]
    blobs = [(r["base"], p.read_safe(r["base"], r["size"])) for r in img]
    print("cached %.1f MB of image" % (sum(len(b) for _, b in blobs) / 1048576))

    def search_module(needle, align=1):
        out = []
        for b, data in blobs:
            for i in mk.find_needle(data, needle, align=align):
                out.append(b + i)
        return out

    def mread(addr, n):
        for b, data in blobs:
            if b <= addr and addr + n <= b + len(data):
                return data[addr - b: addr - b + n]
        return p.read(addr, n)

    vt = {}
    for name, tds in sorted(want.items()):
        found = []
        for na in tds:
            rva = (na - 16) - base
            for colp12 in search_module(rva.to_bytes(4, "little"), align=4):
                col = colp12 - 12
                head = mread(col, 24)
                if len(head) < 24: continue
                if int.from_bytes(head[0:4], "little") not in (0, 1): continue
                if int.from_bytes(head[12:16], "little") != rva: continue
                for holder in search_module(col.to_bytes(8, "little"), align=8):
                    found.append(holder + 8)
        vt[name] = sorted(set(found))
        print("%-52s -> %s" % (name[:52], ["0x%x" % (v - base) for v in vt[name][:4]]))

    allv = {}
    for name, vs in vt.items():
        for v in vs: allv[v] = name

    print("\n=== heap scan for %d vtables ===" % len(allv))
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    t0 = time.time()
    inst = collections.defaultdict(list)
    needles = {v.to_bytes(8, "little"): v for v in allv}
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n) or b""
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for nd, v in needles.items():
                for i in mk.find_needle(data, nd, align=8):
                    if len(inst[v]) < 60000:
                        inst[v].append(a0 + i)
            off += n
    print("scanned in %.1fs" % (time.time() - t0))

    out = {}
    for v, name in sorted(allv.items(), key=lambda kv: -len(inst[kv[0]])):
        addrs = sorted(inst[v])
        print("\n%s  vt+0x%x  -> %d instances" % (name[:60], v - base, len(addrs)))
        out[name + "@0x%x" % (v - base)] = {
            "vtable_rva": "0x%x" % (v - base),
            "count": len(addrs),
            "addrs": ["0x%x" % a for a in addrs[:5000]],
        }
        for a in addrs[:2]:
            print(mk.hexdump(p.read_safe(a, 192), a))
    mk.jdump(out, os.path.join(mk.RESULTS, "80_tactic.json"))
    print("\nwrote results/80_tactic.json")
