"""Job 95 - phase timings after the merge, plus: is the date in the record?"""
import sys, time, collections
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\ui")
import engine, fm26

T = {}
def wrap(cls, name):
    orig = getattr(cls, name)
    def f(self, *a, **k):
        t0 = time.time(); r = orig(self, *a, **k); T[name] = T.get(name, 0) + time.time() - t0
        return r
    setattr(cls, name, f)
for n in ("_sweep", "_parse_players", "_read_contracts", "_read_names",
          "_read_clubs", "_find_game_date", "_fit_market", "_regions"):
    wrap(engine.Rose, n)

r = engine.Rose()
t0 = time.time(); ok = r.attach(); total = time.time() - t0
print("attach %.1fs ok=%s players=%d" % (total, ok, len(r.players)))
for k, v in sorted(T.items(), key=lambda kv: -kv[1]):
    print("   %-18s %6.1fs" % (k, v))

# how much memory are we actually reading?
import ctypes
h = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, r.pid)
regs = r._regions(h)
tot = sum(sz for _, sz in regs)
print("\nheap: %d regions, %.2f GB committed private+readable" % (len(regs), tot / (1 << 30)))

# is the in-game date sitting at a fixed offset inside the player record?
print("\nlooking for the packed date inside the record itself...")
packed = (r.game_date.year << 16) | (r.game_date.timetuple().tm_yday)
want = packed.to_bytes(4, "little")
hits = collections.Counter()
sample = r.players[:4000]
for pl in sample:
    blob = r._read(h, pl.address, fm26.RECORD_SIZE)
    if len(blob) < fm26.RECORD_SIZE:
        continue
    i = blob.find(want)
    while i != -1:
        hits[i] += 1
        i = blob.find(want, i + 1)
print("  date %s packed 0x%08x" % (r.game_date, packed))
for off, c in hits.most_common(6):
    print("   offset +%-4d in %d/%d records" % (off, c, len(sample)))
if not hits:
    print("   not in the record - the date lives elsewhere")
engine.k32.CloseHandle(h)
