"""Job 81 - walk TACTICS_CREATOR_ARRAY -> the club's tactics.

job80 found TACTICS_CREATOR_ARRAY (vtable rva 0x4590e48), 10 instances, and one
of them holds Celtic's db::TEAM pointer at +0x40 - the same address the engine
resolves for Rose Bot. So the layout is roughly:

    +0x00  vtable
    +0x20  begin \
    +0x28  end    > vector<TACTICS_CREATOR*>
    +0x30  cap   /
    +0x38  ? another object
    +0x40  db::TEAM  (owner)

This job resolves every instance, names the club through TEAM+48 -> CLUB+256,
then dumps the pointed-at TACTICS_CREATOR objects so we can find the 11 slots.
"""
import json, os, sys, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
import memkit as mk

VT_RVA = 0x4590e48
OFF_T_CLUB, OFF_CL_NAME = 48, 256

def read_name(p, addr):
    """fm26 2-hop name chain: ptr -> obj; [obj+0] -> string record + 12."""
    o = p.u64(addr)
    if not (0x10000000000 < o < 0x7FF000000000): return None
    s = p.u64(o)
    if not (0x10000000000 < s < 0x7FF000000000): return None
    raw = p.read_safe(s, 64)
    e = raw.find(b"\0")
    try: return raw[:e if e >= 0 else 64].decode("utf-8", "replace") or None
    except Exception: return None

pid, exe = mk.find_fm()
print("attached to %s (pid %d)" % (exe, pid))
with mk.Proc(pid) as p:
    gp = next(m for m in p.modules() if m["name"].lower() == "game_plugin.dll")
    vt = gp["base"] + VT_RVA
    print("TACTICS_CREATOR_ARRAY vtable = 0x%x" % vt)

    needle = vt.to_bytes(8, "little")
    hits = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            data = p.read(r["base"] + off, n) or p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(data, needle, align=8):
                hits.append(r["base"] + off + i)
            off += n
    print("found %d TACTICS_CREATOR_ARRAY instances\n" % len(hits))

    out = {}
    for a in sorted(hits):
        team = p.u64(a + 0x40)
        club = None
        if 0x10000000000 < team < 0x7FF000000000:
            cl = p.u64(team + OFF_T_CLUB)
            if 0x10000000000 < cl < 0x7FF000000000:
                club = read_name(p, cl + OFF_CL_NAME)
        beg, end, cap = p.u64(a + 0x20), p.u64(a + 0x28), p.u64(a + 0x30)
        n = (end - beg) // 8 if end > beg and (end - beg) < 4096 else 0
        print("=" * 78)
        print("array 0x%x  team 0x%x  club %s   vec 0x%x..0x%x  (%d ptrs)"
              % (a, team, club, beg, end, n))
        print(mk.hexdump(p.read_safe(a, 96), a))
        entry = {"addr": "0x%x", "team": "0x%x" % team, "club": club, "creators": []}
        entry["addr"] = "0x%x" % a
        for k in range(min(n, 12)):
            c = p.u64(beg + k * 8)
            if not (0x10000000000 < c < 0x7FF000000000):
                continue
            blob = p.read_safe(c, 768)
            print("\n  --- creator[%d] @ 0x%x" % (k, c))
            print(mk.hexdump(blob[:384], c))
            runs = mk.find_runs(blob, 1, 30, 8)
            print("  byte runs 1..30 (len>=8): %s" % [(hex(o), l) for o, l in runs][:12])
            entry["creators"].append({"addr": "0x%x" % c,
                                      "hex": blob.hex()})
        out["0x%x" % a] = entry
        print()
    mk.jdump(out, os.path.join(mk.RESULTS, "81_creator.json"))
    print("wrote results/81_creator.json")
