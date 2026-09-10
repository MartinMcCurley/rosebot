"""Job 93 - where do the 62 seconds of attach actually go?"""
import sys, time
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

for n in ("_read_players", "_read_contracts", "_read_names", "_read_clubs",
          "_find_game_date", "_find_managers", "_fit_market"):
    wrap(engine.Rose, n)

r = engine.Rose()
t0 = time.time(); ok = r.attach(); total = time.time() - t0
print("attach ok=%s total=%.1fs  players=%d" % (ok, total, len(r.players)))
inner = T.get("_read_contracts",0)+T.get("_read_names",0)+T.get("_read_clubs",0)
for k, v in sorted(T.items(), key=lambda kv: -kv[1]):
    note = "  (includes contracts+names+clubs below)" if k == "_read_players" else ""
    print("   %-18s %6.1fs%s" % (k, v, note))
print("   %-18s %6.1fs  <- the heap scan alone" % ("scan only", T.get("_read_players",0)-inner))
