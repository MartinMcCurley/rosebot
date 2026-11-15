"""Job i1 - is the asking price stored, and where is nationality?

Ground truth: Martin's FM26 player search with Hidden > Asking Price, 11 Sept 2026.
Displayed figures are rounded, so every search uses a tolerance, and a hit only
counts when the SAME path matches for several players (cross-player agreement).

A. Asking price: search the record, the contract, one and two pointer hops out,
   and every heap object that points back AT the player.
B. The ratio asking/value, in case it is a formula over things we already read.
C. Nationality: which record offsets point at db::NATION objects, and the names.
"""
import sys, time, struct, collections
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import server, manager
import fm26
from engine import k32, PROCESS_ACCESS

TRUTH = [  # name, asking (displayed), CA, PA
    ("Jonathan Lawson", 145000, 60, 112), ("Bentley Assiedou", 140000, 53, 120),
    ("Dan Carter", 105000, 67, 95), ("Alfie Perry", 95000, 61, 94),
    ("Toby Nelson", 82000, 59, 97), ("Josh Bishop", 36500, 54, 80),
    ("Lewis Hayes", 35500, 42, 90), ("Henry Obeng", 35500, 27, 88),
    ("Rex Porter", 34000, 45, 90), ("Ben Nightingale", 32500, 60, 84),
    ("Samson Hewett", 27000, 52, 70), ("Jett Murphy", 25500, 53, 79),
    ("Kai Torres", 24000, 40, 82), ("Cole Fleming", 20500, 61, 72),
]
tol = lambda x: 0.004 * x + 260

r = server.ROSE
t0 = time.time(); r.attach()
print("attach %.0fs, %d players, date %s" % (time.time() - t0, len(r.players), r.game_date))
today = r.today(2025)
found = []
for nm, ask, ca, pa in TRUTH:
    c = [p for p in r.players if p.name == nm and p.ca == ca and p.pa == pa]
    if not c:
        c = [p for p in r.players if p.name == nm]
    if c:
        found.append((c[0], ask))
    else:
        print("   NOT FOUND:", nm)
print("found %d of %d\n" % (len(found), len(TRUTH)))

print("=== B. asking price against what we already read ===")
print("%-18s %-7s %8s %9s %6s %7s %5s %6s %5s" % ("player", "club", "asking", "value", "ratio", "wage", "yrs", "age", "rep"))
for p, ask in found:
    yl = round((p.contract_expiry - today).days / 365.25, 1) if getattr(p, "contract_expiry", None) else None
    age = (today.year - p.dob.year) if p.dob else None
    print("%-18s %-7s %8s %9s %6s %7s %5s %6s %5s" % (p.name[:18], (p.club or "-")[:7], f"{ask:,}",
          f"{p.value:,}" if p.value else "-", "%.2f" % (ask / p.value) if p.value else "-",
          p.wage, yl, age, p.reputation_current))

h = k32.OpenProcess(PROCESS_ACCESS, False, r.pid)
rd = lambda a, n: r._read(h, a, n) or b""
okp = lambda v: 0x10000000000 < v < 0x7FF000000000

def hits(blob, target):
    """(offset, kind, value) for every number in blob within tolerance of target."""
    out, t = [], tol(target)
    for o in range(0, len(blob) - 3, 2):
        v = int.from_bytes(blob[o:o + 4], "little")
        if abs(v - target) <= t:
            out.append((o, "u32", v))
    for o in range(0, len(blob) - 3, 4):
        f = struct.unpack_from("<f", blob, o)[0]
        if f == f and abs(f - target) <= t:
            out.append((o, "f32", round(f, 1)))
    for o in range(0, len(blob) - 7, 8):
        d = struct.unpack_from("<d", blob, o)[0]
        if d == d and abs(d - target) <= t:
            out.append((o, "f64", round(d, 1)))
    return out

def ptrs(blob):
    return [(o, int.from_bytes(blob[o:o + 8], "little")) for o in range(0, len(blob) - 7, 8)
            if okp(int.from_bytes(blob[o:o + 8], "little"))]

print("\n=== A. forward search: record, contract, 1 and 2 hops ===")
agree = collections.defaultdict(dict)       # path -> {player: value}
for p, ask in found:
    rec = rd(p.address, 968)
    roots = [("rec", rec)]
    if okp(p.contract_addr or 0):
        roots.append(("con", rd(p.contract_addr, 200)))
    for tag, blob in roots:
        for o, k, v in hits(blob, ask):
            agree["%s+%d:%s" % (tag, o, k)][p.name] = v
        for o, q in ptrs(blob):
            b1 = rd(q, 2048)
            for o1, k, v in hits(b1, ask):
                agree["%s+%d>+%d:%s" % (tag, o, o1, k)][p.name] = v
            for o1, q2 in ptrs(b1[:512]):
                b2 = rd(q2, 1024)
                for o2, k, v in hits(b2, ask):
                    agree["%s+%d>+%d>+%d:%s" % (tag, o, o1, o2, k)][p.name] = v
good = sorted(((len(v), k) for k, v in agree.items() if len(v) >= 3), reverse=True)
print("paths matching 3+ players: %d" % len(good))
for n, k in good[:25]:
    print("   %2d/%d  %-28s %s" % (n, len(found), k, dict(list(agree[k].items())[:4])))

print("\n=== A2. reverse search: heap objects that point AT these players ===")
needles = {p.name: (p.address.to_bytes(8, "little"), 8, None) for p, _ in found}
t0 = time.time()
back = r._sweep(h, needles, "back-references")
print("sweep %.0fs" % (time.time() - t0))
ragree = collections.defaultdict(dict)
for p, ask in found:
    refs = [a for a in back.get(p.name, []) if a != p.address]
    for a in refs:
        base = a - 1024
        blob = rd(base, 2048)
        for o, k, v in hits(blob, ask):
            ragree["ref%+d:%s" % (o - 1024, k)][p.name] = v
    print("   %-18s referenced from %d places" % (p.name, len(refs)))
rgood = sorted(((len(v), k) for k, v in ragree.items() if len(v) >= 3), reverse=True)
print("reverse offsets matching 3+ players: %d" % len(rgood))
for n, k in rgood[:25]:
    print("   %2d/%d  %-18s %s" % (n, len(found), k, dict(list(ragree[k].items())[:4])))

print("\n=== C. nationality ===")
nvt = collections.Counter()
for p in r.players[:5000]:
    if not okp(p.team_addr or 0):
        continue
    cl = int.from_bytes(rd(p.team_addr + fm26.OFF_T_CLUB, 8), "little")
    if okp(cl):
        n = int.from_bytes(rd(cl + fm26.OFF_CL_NATION, 8), "little")
        if okp(n):
            nvt[int.from_bytes(rd(n, 8), "little")] += 1
vt = nvt.most_common(1)[0][0] if nvt else 0
print("db::NATION vtable (from CLUB+216): 0x%x  seen %s" % (vt, nvt.most_common(3)))
cnt = collections.Counter()
sample = [p for p in r.players if p.name][:3000]
for p in sample:
    rec = rd(p.address, 968)
    for o, q in ptrs(rec):
        if int.from_bytes(rd(q, 8), "little") == vt:
            cnt[o] += 1
print("record offsets pointing at a NATION (of %d players): %s" % (len(sample), cnt.most_common(8)))

def nation_names(n):
    out = []
    for o in range(0, 1200, 8):
        t = fm26.read_name(rd, n + o)
        if t and 1 < len(t) < 40:
            out.append((o, t))
    return out
shown = set()
tests = [p for p, _ in found[:3]] + [p for p in r.players if p.name and "Del Lungo" in p.name][:3]
for p in tests:
    rec = rd(p.address, 968)
    row = []
    for o, _ in cnt.most_common(4):
        n = int.from_bytes(rec[o:o + 8], "little")
        if okp(n) and int.from_bytes(rd(n, 8), "little") == vt:
            nm = nation_names(n)
            row.append((o, nm[:3]))
            if n not in shown and len(shown) < 3:
                shown.add(n)
                print("   nation object 0x%x name probe: %s" % (n, nm[:10]))
    print("   %-24s %-7s %s" % (p.name, p.club, row))
k32.CloseHandle(h)
