"""Job 03 - RTTI class names + the Genie Scout anchor.

(A) game_plugin.dll is native MSVC C++. Every polymorphic class compiled with
    RTTI leaves a TypeDescriptor in the data section whose name is a mangled
    string starting ".?AV". Dumping those gives us SI's actual class names -
    turning blind byte-scanning into named structure discovery.

(B) Replicate what gsg/shortlist_debug.log shows Genie Scout doing:
    target = game_plugin.dll base + 0x4697278, scan for an 8-byte pointer
    equal to target, then read {begin, end} after it and walk the array.
"""

import collections
import os
import re
import time

import memkit as mk

GS_RVA = 0x4697278

pid, exe = mk.find_fm()
print("attached to %s (pid %d)\n" % (exe, pid))

with mk.Proc(pid) as p:
    mods = p.modules()
    gp = next((m for m in mods if m["name"].lower() == "game_plugin.dll"), None)
    if gp is None:
        raise SystemExit("game_plugin.dll not loaded")
    base, size = gp["base"], gp["size"]
    print("game_plugin.dll base=0x%016x size=%.1f MB" % (base, size / 1048576))

    # ------------------------------------------------------------ (A) RTTI
    t0 = time.time()
    print("\n=== (A) RTTI class names in game_plugin.dll ===")
    img = [r for r in p.regions(types=(mk.MEM_IMAGE,))
           if base <= r["base"] < base + size]
    print("module has %d committed regions, %.1f MB"
          % (len(img), sum(r["size"] for r in img) / 1048576))

    names = {}      # addr -> mangled name
    for r in img:
        data = p.read_safe(r["base"], r["size"])
        for i in mk.find_needle(data, b".?AV"):
            end = data.find(b"\x00", i, i + 400)
            if end == -1:
                continue
            try:
                nm = data[i:end].decode("ascii")
            except UnicodeDecodeError:
                continue
            if len(nm) > 6:
                names[r["base"] + i] = nm

    print("found %d RTTI type names in %.1fs" % (len(names), time.time() - t0))

    def demangle(nm):
        # ".?AVCPerson@@" -> "CPerson";  ".?AVFoo@ns@@" -> "ns::Foo"
        s = nm[4:]
        s = s.rstrip("@")
        parts = [x for x in s.split("@") if x]
        return "::".join(reversed(parts)) if parts else nm

    pretty = sorted({demangle(v) for v in names.values()})
    print("unique classes: %d" % len(pretty))

    KEYS = ("person", "player", "attrib", "staff", "club", "team", "squad",
            "contract", "match", "tactic", "position", "ability", "scout",
            "injur", "train", "transfer", "nation", "comp", "fixture")
    print("\n--- classes whose name matches a domain keyword ---")
    shown = 0
    for nm in pretty:
        low = nm.lower()
        if any(k in low for k in KEYS):
            print("   ", nm)
            shown += 1
            if shown >= 300:
                print("    ... (truncated, full list in results/03_rtti.json)")
                break
    if not shown:
        print("    none matched - see the full list in results/03_rtti.json")

    mk.jdump({"module_base": base, "module_size": size,
              "names": {"0x%x" % a: v for a, v in sorted(names.items())},
              "unique": pretty},
             os.path.join(mk.RESULTS, "03_rtti.json"))
    print("\nwrote results/03_rtti.json (%d names)" % len(names))

    # ---------------------------------------------------------- (B) anchor
    print("\n=== (B) Genie Scout anchor scan ===")
    target = base + GS_RVA
    print("target pointer value = 0x%016x  (base + 0x%x)" % (target, GS_RVA))
    vt = p.read(target, 8 * 12)
    print("vtable at target: %s"
          % ["0x%x" % int.from_bytes(vt[i:i + 8], "little") for i in range(0, len(vt), 8)][:6])

    # MSVC RTTI: the pointer just before a vtable is its CompleteObjectLocator.
    col_ptr = p.u64(target - 8)
    if col_ptr and base <= col_ptr < base + size:
        col = p.read(col_ptr, 24)
        if len(col) == 24:
            td_rva = int.from_bytes(col[12:16], "little")
            td = base + td_rva
            nm = p.read(td + 16, 128).split(b"\x00")[0].decode("ascii", "replace")
            print("anchor class (via RTTI) : %s   ->  %s" % (nm, demangle(nm) if nm.startswith(".?AV") else nm))
    else:
        print("no COL pointer before vtable (col_ptr=%s)" % (hex(col_ptr) if col_ptr else None))

    needle = target.to_bytes(8, "little")
    regions = p.regions(types=(mk.MEM_PRIVATE,), writable_only=True)
    print("scanning %d private RW regions for that pointer..."
          % len(regions))
    t0 = time.time()
    hits = []
    for r in regions:
        off = 0
        while off < r["size"]:
            n = min(32 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n)
            if len(data) < n:
                data = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(data, needle, align=8):
                hits.append(r["base"] + off + i)
            off += n
    print("found %d occurrences in %.1fs" % (len(hits), time.time() - t0))

    accepted = []
    for a in hits[:4000]:
        blk = p.read(a, 0x40)
        if len(blk) < 0x40:
            continue
        words = [int.from_bytes(blk[i:i + 8], "little") for i in range(0, 0x40, 8)]
        for si in (1, 2):                      # {vptr,begin,end} or {vptr,_,begin,end}
            s, e = words[si], words[si + 1]
            if s > 0x300000 and e > s and (e - s) % 8 == 0:
                cnt = (e - s) // 8
                if 8 <= cnt <= 4_000_000:
                    accepted.append((a, si, s, e, cnt))
                    break

    print("\naccepted vector-like candidates: %d" % len(accepted))
    for a, si, s, e, cnt in accepted[:25]:
        print("  obj=0x%016x fields@+0x%x  begin=0x%x end=0x%x count=%d"
              % (a, si * 8, s, e, cnt))

    # Walk the biggest one - Genie Scout's accepted hit had 46,414 entries.
    if accepted:
        a, si, s, e, cnt = max(accepted, key=lambda x: x[4])
        print("\n--- walking largest candidate: %d entries at 0x%x ---" % (cnt, s))
        raw = p.read_safe(s, min(cnt, 64) * 8)
        ents = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, len(raw), 8)]
        print("first 24 entries as u64 :", ["0x%x" % v for v in ents[:24]])
        print("first 24 as u32 pairs   :",
              [(v & 0xFFFFFFFF, v >> 32) for v in ents[:24]])
        ptrish = sum(1 for v in ents if v > 0x10000000000)
        print("entries that look like pointers: %d/%d" % (ptrish, len(ents)))
        if ptrish > len(ents) * 0.7:
            print("\n  dereferencing first 3 entries (128 bytes each):")
            for v in ents[:3]:
                d = p.read(v, 128)
                if d:
                    print(mk.hexdump(d, v))
                    print("  ---")
        mk.jdump({"obj": a, "begin": s, "end": e, "count": cnt,
                  "sample": ["0x%x" % v for v in ents]},
                 os.path.join(mk.RESULTS, "03_anchor.json"))
        print("wrote results/03_anchor.json")
