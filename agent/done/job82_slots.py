"""Job 82 - inside TACTICS_CREATOR: the 11 slots.

job81 showed each TACTICS_CREATOR is small and holds a std::vector at +0x08:
    +0x08 begin  +0x10 end  +0x18 cap
with end-begin = 0x58 (88 bytes) for two of Celtic's creators. 88 = 11 x 8,
and 11 is the number of players in a tactic, so this is very likely the slot
list. This job dumps that vector raw, treats the entries both as pointers and
as packed structs, and prints anything that looks like a position/role/duty.
"""
import json, os, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import memkit as mk
import fm26

VT_RVA = 0x4590e48
VALID = lambda a: 0x10000000000 < a < 0x7FF000000000

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    vt = gp["base"] + VT_RVA
    rd = lambda a, n: p.read_safe(a, n)

    hits = []
    needle = vt.to_bytes(8, "little")
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n) or p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(data, needle, align=8):
                hits.append(r["base"] + off + i)
            off += n
    print("%d TACTICS_CREATOR_ARRAY instances\n" % len(hits))

    out = {}
    for a in sorted(hits):
        team = p.u64(a + 0x40)
        club = None
        if VALID(team):
            cl = p.u64(team + fm26.OFF_T_CLUB)
            if VALID(cl):
                club = fm26.read_name(rd, cl + fm26.OFF_CL_NAME)
        beg, end = p.u64(a + 0x20), p.u64(a + 0x28)
        n = (end - beg) // 8 if end > beg and (end - beg) < 4096 else 0
        print("=" * 78)
        print("array 0x%x   club=%-14s team=0x%x   %d creators" % (a, club, team, n))
        rec = {"club": club, "team": "0x%x" % team, "creators": []}
        for k in range(n):
            c = p.u64(beg + k * 8)
            if not VALID(c):
                print("  creator[%d] bad ptr 0x%x" % (k, c)); continue
            b2, e2 = p.u64(c + 8), p.u64(c + 0x10)
            span = e2 - b2 if e2 > b2 else 0
            print("\n  creator[%d] @0x%x   inner 0x%x..0x%x  span=%d" % (k, c, b2, e2, span))
            print("   head:", p.read_safe(c, 64).hex())
            cr = {"addr": "0x%x" % c, "head": p.read_safe(c, 64).hex(), "span": span,
                  "entries": []}
            if not (VALID(b2) and 0 < span <= 4096):
                rec["creators"].append(cr); continue
            raw = p.read_safe(b2, span)
            cr["raw"] = raw.hex()
            print("   raw:", " ".join(raw[i:i+8].hex() for i in range(0, min(span, 128), 8)))
            # entries as pointers?
            asptr = [int.from_bytes(raw[i:i+8], "little") for i in range(0, span, 8)]
            good = sum(1 for v in asptr if VALID(v))
            print("   %d/%d entries look like pointers" % (good, len(asptr)))
            if good >= len(asptr) * 0.6:
                for j, v in enumerate(asptr):
                    if not VALID(v):
                        print("    [%2d] 0x%016x  (not a pointer)" % (j, v)); continue
                    d = p.read_safe(v, 96)
                    print("    [%2d] 0x%x  %s" % (j, v, d[:48].hex()))
                    cr["entries"].append({"ptr": "0x%x" % v, "data": d.hex()})
            rec["creators"].append(cr)
        out["0x%x" % a] = rec
        print()
    mk.jdump(out, os.path.join(mk.RESULTS, "82_slots.json"))
    print("wrote results/82_slots.json")
