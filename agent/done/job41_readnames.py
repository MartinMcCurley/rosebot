"""Job 41 - verify the name link and read names for every player.

  player +728 -> obj ; [obj+0] -> (name_record + 12) ; length at that address,
                                   UTF-8 text at +4
  player +736 -> the same, for the surname

Earlier sweeps searched for pointers to record+0 and record+16 and found none.
The pointer is to record+12. Twelve bytes.
"""
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import os, time
import memkit as mk

PVT_RVA, STRIDE, ID_OFF = 0x4509828, 968, 660
OFF_FIRST, OFF_LAST = 728, 736
KNOWN = {
    2002131583: "Alex Mills", 2002133839: "Wouter Smit",
    2002181264: "Txomin Martínez", 2000269944: "Flávio Ferreira",
    2000391880: "Gary Robinson",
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
    addrs.sort()
    print("%d player records\n" % len(addrs))

    def deref_name(rec, off):
        a = int.from_bytes(rec[off:off + 8], "little")
        if not (0x10000000000 < a < 0x7FF000000000):
            return None
        b = int.from_bytes(p.read(a, 8) or b"\0" * 8, "little")
        if not (0x10000000000 < b < 0x7FF000000000):
            return None
        head = p.read(b, 4)
        if len(head) < 4:
            return None
        ln = int.from_bytes(head, "little")
        if not (0 < ln <= 60):
            return None
        t = p.read(b + 4, ln)
        if len(t) < ln:
            return None
        try:
            return t.decode("utf-8")
        except UnicodeDecodeError:
            return None

    print("=== verification against the five players you gave me ===")
    ok = 0
    for a in addrs:
        rec = p.read_safe(a, STRIDE)
        uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
        if uid not in KNOWN:
            continue
        f, l = deref_name(rec, OFF_FIRST), deref_name(rec, OFF_LAST)
        full = " ".join(x for x in (f, l) if x)
        good = full == KNOWN[uid]
        ok += good
        print("  uid %-11d %-22r vs %-22r  %s" % (uid, full, KNOWN[uid], "MATCH" if good else "no"))
    print("  %d/%d matched\n" % (ok, len(KNOWN)))

    print("=== reading every name ===")
    t0 = time.time()
    named = 0
    out = {}
    for a in addrs:
        rec = p.read_safe(a, STRIDE)
        uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
        f, l = deref_name(rec, OFF_FIRST), deref_name(rec, OFF_LAST)
        if f or l:
            out[uid] = " ".join(x for x in (f, l) if x)
            named += 1
    print("read %d names from %d records in %.1fs" % (named, len(addrs), time.time() - t0))

    ca_off = 612
    best = []
    for a in addrs:
        rec = p.read_safe(a, STRIDE)
        uid = int.from_bytes(rec[ID_OFF:ID_OFF + 4], "little")
        ca = int.from_bytes(rec[ca_off:ca_off + 2], "little")
        if uid in out and 0 < ca < 250:
            best.append((ca, uid, out[uid]))
    best.sort(reverse=True)
    print("\n=== the ten best players in your save, by name ===")
    for ca, uid, nm in best[:10]:
        print("   CA %3d  %-28s uid %d" % (ca, nm, uid))
    mk.jdump(out, os.path.join(mk.RESULTS, "41_names.json"))
    print("\nwrote results/41_names.json (%d names)" % len(out))
