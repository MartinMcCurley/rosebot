"""Job 01 - attach to FM26 and survey the address space.

Answers: can we open the process, what modules are loaded, how much memory is
there to scan, and does the Genie Scout anchor RVA (0x4697278) land inside a
real module?
"""

import os
import sys

import memkit as mk

GS_RVA = 0x4697278          # from gsg/shortlist_debug.log
GS_LOGGED_BASE = 0x7FF9CD5B0000
GS_LOGGED_BUILD = 2329565

print("python      :", sys.version.replace("\n", " "))
print("bits        :", 64 if sys.maxsize > 2**32 else 32)
print("numpy       :", "yes" if mk.np is not None else "NO (scans will be slow)")
print("admin       :", end=" ")
try:
    import ctypes
    print("yes" if ctypes.windll.shell32.IsUserAnAdmin() else "no")
except Exception as e:
    print("unknown (%s)" % e)

print()
procs = [p for p in mk.list_processes() if "fm" in p[1].lower() or "genie" in p[1].lower()]
print("candidate processes:", procs)

pid, exe = mk.find_fm()
print("attached to : %s (pid %d)" % (exe, pid))

with mk.Proc(pid) as p:
    mods = p.modules()
    print("\nmodules: %d loaded. Largest 25 by image size:" % len(mods))
    print("%-38s %-18s %12s" % ("name", "base", "size"))
    for m in mods[:25]:
        print("%-38s 0x%016x %12s" % (m["name"][:38], m["base"], "%.1f MB" % (m["size"] / 1048576)))

    print("\nGenie Scout anchor check (rva=0x%x):" % GS_RVA)
    print("  GS logged base 0x%x -> target 0x%x" % (GS_LOGGED_BASE, GS_LOGGED_BASE + GS_RVA))
    hits = []
    for m in mods:
        if m["size"] > GS_RVA:
            tgt = m["base"] + GS_RVA
            probe = p.read(tgt, 32)
            hits.append((m["name"], m["base"], tgt, probe.hex() if probe else "<unreadable>"))
    if hits:
        for name, base, tgt, hx in hits:
            print("  module %-30s base=0x%016x target=0x%016x" % (name, base, tgt))
            print("      bytes @target: %s" % hx)
    else:
        print("  NO module is large enough to contain that RVA.")
        print("  -> GS anchors on a module not currently loaded, or the build changed.")

    for t, label in ((mk.MEM_PRIVATE, "PRIVATE"), (mk.MEM_IMAGE, "IMAGE"), (mk.MEM_MAPPED, "MAPPED")):
        rs = p.regions(types=(t,))
        tot = sum(r["size"] for r in rs)
        rw = [r for r in rs if r["protect"] & 0x04]
        print("\n%-8s regions: %5d  total %8.1f MB   (READWRITE: %5d / %8.1f MB)"
              % (label, len(rs), tot / 1048576, len(rw), sum(r["size"] for r in rw) / 1048576))
        big = sorted(rs, key=lambda r: -r["size"])[:8]
        for r in big:
            print("     0x%016x  %8.1f MB  protect=0x%02x" % (r["base"], r["size"] / 1048576, r["protect"]))

    mk.jdump(
        {"pid": pid, "exe": exe, "modules": mods},
        os.path.join(mk.RESULTS, "01_modules.json"),
    )
print("\nwrote results/01_modules.json")
