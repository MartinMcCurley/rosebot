"""Job h1 - why does the UI say 'no manager named Rose Bot found'?

1. Ask the RUNNING Rose-bot server what it currently sees (/api/status, /api/managers).
2. Do a fresh attach in this process and list managers the same way the UI does.
3. Sweep all four HUMAN_NON_PLAYER vtables and print every instance's names,
   contract chain and club, so a manager missed by the primary vtable shows up.
4. Find Hornchurch among the clubs and where it ranks in /api/clubs (top 400 cut).
"""
import sys, json, time, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")


def get(path):
    try:
        with urllib.request.urlopen("http://127.0.0.1:8765" + path, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"_error": repr(e)}

print("=== 1. the RUNNING app ===")
st = get("/api/status")
if "_error" in st:
    print("   server not reachable:", st["_error"])
else:
    for k in ("attached", "pid", "game_date", "attached_at", "loaded_at", "busy", "phase"):
        v = st.get(k)
        if k in ("attached_at", "loaded_at") and v:
            v = "%s (%s)" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(v)), v)
        print("   %-12s %s" % (k, v))
    print("   /api/managers ->", json.dumps(get("/api/managers"), ensure_ascii=False))

import server, manager
import fm26
from engine import k32, PROCESS_ACCESS
r = server.ROSE
t0 = time.time(); ok = r.attach()
print("\n=== 2. fresh attach in this job: ok=%s %.0fs ===" % (ok, time.time() - t0))
print("   error:", r.error, " pid:", r.pid, " date:", r.game_date, " players:", len(r.players))
print("   primary-vtable manager instances:", ["0x%x" % a for a in r.human_managers])
ms = manager.managers(r)
for m in ms:
    print("   %-24s team=%s club=%s" % (m["name"], m["team"], m["club"]))
print("   UI would pick:", next((m for m in ms if "rose" in m["name"].lower()), None))

print("\n=== 3. every HUMAN_NON_PLAYER instance across all four vtables ===")
h = k32.OpenProcess(PROCESS_ACCESS, False, r.pid)
rd = lambda a, n: r._read(h, a, n)
u64 = lambda a: int.from_bytes(rd(a, 8) or b"\0" * 8, "little")
ok_ptr = lambda v: 0x10000000000 < v < 0x7FF000000000
needles = {rva: ((r.module_base + rva).to_bytes(8, "little"), 8, None) for rva in r.HUMAN_VT_RVAS}
found = r._sweep(h, needles, "all human vtables")
for rva, addrs in found.items():
    for a in sorted(set(addrs)):
        names = {o: fm26.read_name(rd, a + o) for o in (40, 48, 80, 88)}
        cp = u64(a + fm26.OFF_M_CONTRACT)
        team = u64(cp + fm26.OFF_MC_TEAM) if ok_ptr(cp) else 0
        club = u64(team + fm26.OFF_T_CLUB) if ok_ptr(team) else 0
        cn = fm26.read_name(rd, club + fm26.OFF_CL_NAME) if ok_ptr(club) else None
        print("   vt 0x%x  inst 0x%x  names %s  contract 0x%x team 0x%x club %s"
              % (rva, a, {k: v for k, v in names.items() if v}, cp, team, cn))
# look for 'Rose' anywhere as a name in the first 1400 bytes of each instance
print("\n   name hits for 'rose'/'bot' at any offset:")
for rva, addrs in found.items():
    for a in sorted(set(addrs)):
        for o in range(0, 1400, 8):
            t = fm26.read_name(rd, a + o)
            if t and ("rose" in t.lower() or t.lower() == "bot"):
                print("     vt 0x%x inst 0x%x +%d = %r" % (rva, a, o, t))

print("\n=== 4. Hornchurch ===")
seen = {}
for pl in r.players:
    if not pl.team_addr or not pl.club:
        continue
    e = seen.setdefault(pl.team_addr, {"club": pl.club, "n": 0, "ca": 0, "team": "0x%x" % pl.team_addr})
    e["n"] += 1; e["ca"] = max(e["ca"], pl.ca)
rows = [e for e in seen.values() if e["n"] >= 16]
rows.sort(key=lambda e: (-e["ca"], e["club"]))
print("   clubs with >=16 players: %d (UI shows the top 400)" % len(rows))
for i, e in enumerate(rows):
    if e["club"].lower().startswith("hor") or "horn" in e["club"].lower():
        print("   rank %d: %s" % (i + 1, e))
for e in seen.values():
    if "horn" in e["club"].lower() or e["club"].upper() == "HOR":
        print("   any-size match:", e)
k32.CloseHandle(h)
