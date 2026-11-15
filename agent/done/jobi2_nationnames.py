"""Job i2 - read a db::NATION's name, and list the nations of the market.

Player +752 -> db::NATION (3000 of 3000 players, same vtable as CLUB+216).
fm26.read_name found nothing on the nation object, so look for text any way
it could be stored: inline ASCII/UTF-16, length-prefixed at a pointer target,
or one hop further. Anchor: Hornchurch's own nation must be England, Celtic's
Scotland, and Tommaso Del Lungo's (ENT) presumably Italy.
"""
import sys, time, collections, re
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server
import fm26
from engine import k32, PROCESS_ACCESS

r = server.ROSE
r.attach()
h = k32.OpenProcess(PROCESS_ACCESS, False, r.pid)
rd = lambda a, n: r._read(h, a, n) or b""
u64 = lambda a: int.from_bytes(rd(a, 8), "little")
okp = lambda v: 0x10000000000 < v < 0x7FF000000000
NAT = 752

def club_nation(p):
    if not okp(p.team_addr or 0):
        return 0
    cl = u64(p.team_addr + fm26.OFF_T_CLUB)
    return u64(cl + fm26.OFF_CL_NATION) if okp(cl) else 0

def texts_at(a, n=96):
    """Length-prefixed UTF-8 at a..a+32, and inline runs."""
    out = []
    b = rd(a, n)
    for k in range(0, 33, 4):
        if k + 4 > len(b): break
        L = int.from_bytes(b[k:k + 4], "little")
        if 2 <= L <= 40 and k + 4 + L <= len(b):
            try:
                t = b[k + 4:k + 4 + L].decode("utf-8")
                if t.isprintable() and re.search(r"[A-Za-z]{2}", t):
                    out.append(("len@%d" % k, t))
            except UnicodeDecodeError:
                pass
    for m in re.finditer(rb"[A-Za-z][A-Za-z .'-]{2,30}", b):
        out.append(("ascii@%d" % m.start(), m.group().decode()))
    for m in re.finditer(rb"(?:[A-Za-z .'-]\x00){3,30}", b):
        out.append(("utf16@%d" % m.start(), m.group().decode("utf-16-le")))
    return out

def probe(nat, label):
    print("\n--- %s  nation 0x%x ---" % (label, nat))
    blob = rd(nat, 1024)
    seen = 0
    for kind, t in texts_at(nat, 1024):
        print("   inline %s %r" % (kind, t)); seen += 1
    for o in range(0, 1024, 8):
        q = int.from_bytes(blob[o:o + 8], "little")
        if not okp(q): continue
        for kind, t in texts_at(q):
            print("   +%d -> %s %r" % (o, kind, t)); seen += 1
        for k in range(0, 64, 8):
            q2 = u64(q + k)
            if okp(q2):
                for kind, t in texts_at(q2):
                    print("   +%d -> +%d -> %s %r" % (o, k, kind, t)); seen += 1
        if seen > 60: break

hor = [p for p in r.players if p.club == "HOR" and p.team_addr == 0x10a46c98198] or [p for p in r.players if p.club == "HOR"]
cel = [p for p in r.players if p.club == "Celtic"]
dl = [p for p in r.players if p.name and "Del Lungo" in p.name]
anchors = []
if hor: anchors.append(("Hornchurch club nation (England?)", club_nation(hor[0])))
if cel: anchors.append(("Celtic club nation (Scotland?)", club_nation(cel[0])))
if dl: anchors.append(("Del Lungo nationality (Italy?)", u64(dl[0].address + NAT)))
for label, n in anchors:
    probe(n, label)

print("\n=== nationalities in the save, most common, with an example player and club ===")
cnt = collections.Counter(); ex = {}
for p in r.players:
    n = u64(p.address + NAT)
    cnt[n] += 1
    if n not in ex and p.name and p.club: ex[n] = (p.name, p.club)
for n, c in cnt.most_common(40):
    print("   0x%x  %6d  e.g. %s" % (n, c, ex.get(n)))
k32.CloseHandle(h)
