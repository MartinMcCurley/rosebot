"""Job 05 - RTTI class name -> vtable -> every live instance.

MSVC lays this out predictably on x64:

    TypeDescriptor : [vfptr][spare][mangled name ".?AVPLAYER@db@@"]
                     so  TypeDescriptor = name_address - 16

    CompleteObjectLocator (COL) : u32 sig, u32 offset, u32 cdOffset,
                                  u32 pTypeDescriptor (RVA), u32 pClassDescriptor (RVA), ...
                     so a COL is findable by searching .rdata for the TD's RVA

    vtable : the pointer immediately BEFORE vtable[0] is the COL
                     so  vtable = (address holding the COL pointer) + 8

Then every live object of that class begins with that vtable pointer, so a
single aligned scan of the heap enumerates all of them. No value-change loop,
no guessing - the game tells us where its own players are.
"""

import collections
import json
import os
import time

import memkit as mk

TARGETS = [
    "db::PLAYER", "db::ACTUAL_PLAYER", "db::EXTERN_PLAYER", "db::VIRTUAL_PLAYER",
    "db::PERSON", "db::ACTUAL_PERSON", "db::BASIC_PERSON", "db::CLIENT_PERSON",
    "GAME_PLAYER", "GAME_ACTUAL_PLAYER", "GAME_PERSON", "GAME_ACTUAL_PERSON",
    "db::ACTUAL_PLAYER_AND_NON_PLAYER", "GAME_TEAM", "GAME_CLUB", "GAME_CONTRACT",
]

def demangle(nm):
    s = nm[4:].rstrip("@")
    parts = [x for x in s.split("@") if x]
    return "::".join(reversed(parts)) if parts else nm

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))

rtti = json.load(open(os.path.join(mk.RESULTS, "03_rtti.json"), encoding="utf-8"))
old_base = int(rtti["module_base"])
name_by_addr = {int(a, 16): v for a, v in rtti["names"].items()}
print("loaded %d RTTI names (captured at base 0x%x)" % (len(name_by_addr), old_base))

with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    base, size = gp["base"], gp["size"]
    print("game_plugin.dll now at 0x%016x (%s)"
          % (base, "same base" if base == old_base else "REBASED, using RVAs"))

    # index target names -> current TypeDescriptor address
    want = {}
    for addr, mang in name_by_addr.items():
        d = demangle(mang)
        if d in TARGETS:
            want.setdefault(d, []).append(base + (addr - old_base))
    print("resolved %d/%d target classes\n" % (len(want), len(TARGETS)))
    for t in TARGETS:
        if t not in want:
            print("   MISSING:", t)

    # cache module image bytes for fast repeated searching
    img = [r for r in p.regions(types=(mk.MEM_IMAGE,)) if base <= r["base"] < base + size]
    print("\ncaching %.1f MB of module image..." % (sum(r["size"] for r in img) / 1048576))
    blobs = [(r["base"], p.read_safe(r["base"], r["size"])) for r in img]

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

    # ---------------------------------------------------- name -> vtables
    vtables = {}
    for name, tds in sorted(want.items()):
        found = []
        for td_name_addr in tds:
            td = td_name_addr - 16
            rva = td - base
            for colplus12 in search_module(rva.to_bytes(4, "little"), align=4):
                col = colplus12 - 12
                head = mread(col, 24)
                if len(head) < 24:
                    continue
                sig = int.from_bytes(head[0:4], "little")
                if sig not in (0, 1):
                    continue
                if int.from_bytes(head[12:16], "little") != rva:
                    continue
                for holder in search_module(col.to_bytes(8, "little"), align=8):
                    found.append(holder + 8)
        vtables[name] = sorted(set(found))
        print("%-36s -> %d vtable(s) %s"
              % (name, len(vtables[name]), ["0x%x" % v for v in vtables[name][:4]]))

    # ------------------------------------------------- vtables -> objects
    print("\n=== scanning heap for instances ===")
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    allv = {}
    for name, vs in vtables.items():
        for v in vs:
            allv[v] = name
    print("looking for %d distinct vtable pointers across %d regions"
          % (len(allv), len(regions)))

    t0 = time.time()
    inst = collections.defaultdict(list)
    needles = {v.to_bytes(8, "little"): v for v in allv}
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            a0 = r["base"] + off
            for nd, v in needles.items():
                for i in mk.find_needle(data, nd, align=8):
                    if len(inst[v]) < 200000:
                        inst[v].append(a0 + i)
            off += n
    print("scanned in %.1fs\n" % (time.time() - t0))

    summary = {}
    for v, name in sorted(allv.items(), key=lambda kv: -len(inst[kv[0]])):
        addrs = sorted(inst[v])
        print("=" * 72)
        print("%s  vtable 0x%x  ->  %d instances" % (name, v, len(addrs)))
        if not addrs:
            continue
        gaps = collections.Counter()
        for i in range(1, len(addrs)):
            g = addrs[i] - addrs[i - 1]
            if 0 < g < (1 << 18):
                gaps[g] += 1
        print("  top allocation gaps:", [(g, c) for g, c in gaps.most_common(8)])
        summary[name + "@0x%x" % v] = {
            "vtable": "0x%x" % v, "count": len(addrs),
            "gaps": gaps.most_common(12),
            "addrs": ["0x%x" % a for a in addrs[:100000]],
        }
        for a in addrs[:2]:
            d = p.read_safe(a, 512)
            print("  instance 0x%x:" % a)
            print(mk.hexdump(d, a))
            runs = mk.find_runs(d, 1, 20, 12)
            print("  runs of 1..20 inside: %s" % [(hex(a + o), l) for o, l in runs])
            print()

    mk.jdump(summary, os.path.join(mk.RESULTS, "05_instances.json"))
    print("wrote results/05_instances.json")
