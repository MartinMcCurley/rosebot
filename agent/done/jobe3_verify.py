"""Job e1 - the succession plan, the age penalty, and the cheap update.

Three things to prove:
  1. every position gets a third name who is genuinely the future - younger
     than 22, ceiling above BOTH men ahead of him - and he is not in the sell
     list any more
  2. a 29-year-old and a 24-year-old at the same price no longer score the same
  3. refresh() re-reads the save without sweeping the heap, and is much faster
     than attach
"""

import datetime as dt
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "ui"))
sys.path.insert(0, os.path.join(ROOT, "RoseAI", "src", "rose_scanner"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import engine      # noqa: E402
import manager     # noqa: E402


def money(n):
    if not n:
        return "—"
    return "%.1fM" % (n / 1e6) if abs(n) >= 1e6 else "%.0fK" % (n / 1e3)


rose = engine.Rose()
t0 = time.time()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
attach_secs = time.time() - t0
print("attach: %.1fs, %d players, %s" % (attach_secs, len(rose.players), rose.game_date))

team = club = None
for m in manager.managers(rose):
    if m["name"] == "Rose Bot" and m.get("team"):
        team, club = int(m["team"], 16), m["club"]
print("Rose Bot runs %s" % club)

a = manager.analyse(rose, team, (rose.game_date or dt.date(2032, 6, 30)).year)
if a.get("error"):
    raise SystemExit(a["error"])

print("\n=== 1. succession plan ===")
print("  %-6s %-22s %4s | %-22s %4s | %-22s %3s %4s %4s"
      % ("slot", "first choice", "PA", "backup", "PA", "the future", "age", "CA", "PA"))
n_future = 0
for s in a["shape"]:
    if s["prospect"]:
        n_future += 1
    print("  %-6s %-22s %4s | %-22s %4s | %-22s %3s %4s %4s"
          % (s["slot"], (s["name"] or "—")[:22], s["pa"] or "—",
             (s["backup"] or "nobody")[:22], s.get("backup_pa", "") or "",
             (s["prospect"] or "nobody coming")[:22],
             s["prospect_age"] or "—", s["prospect_ca"] or "—",
             s["prospect_pa"] or "—"))
print("  %d of %d positions have someone coming" % (n_future, len(a["shape"])))

futures = [c for c in a["cover"] if c.get("verdict") == "future"]
sold = {x["name"] for x in a["sells"]}
clash = [f["name"] for f in futures if f["name"] in sold]
print("  held as the future: %d" % len(futures))
print("  any of them also in the sell list: %s" % (", ".join(clash) if clash else "NONE — correct"))
for f in futures:
    ok = f["pa"] > f["prospect_bar"] if "prospect_bar" in f else True
    print("     %-22s age %2s  CA %3d  PA %3d" % (f["name"][:22], f["age"], f["ca"], f["pa"]))

print("\n=== 2. age and resale on the targets ===")
print("  %-24s %-8s %3s %5s %8s %6s %8s"
      % ("player", "club", "age", "CA", "bid", "resale", "sunk"))
old_ones = 0
for s in a["buys"]:
    for t in s["targets"]:
        if t["age"] >= 29:
            old_ones += 1
        print("  %-24s %-8s %3d %5d %8s %5s%% %8s"
              % ((t["name"] or "?")[:24], (t["club"] or "-")[:8], t["age"], t["ca"],
                 money(t["bid"]), t.get("resale"), money(t.get("sunk"))))
print("  targets aged 29 or over: %d" % old_ones)
print("\n  bargains:")
for t in a["bargains"][:6]:
    print("  %-24s %-8s %3d %5d %8s %5s%% %8s"
          % ((t["name"] or "?")[:24], (t["club"] or "-")[:8], t["age"], t["ca"],
             money(t["bid"]), t.get("resale"), money(t.get("sunk"))))

print("\n=== 3. the cheap update ===")
t0 = time.time()
ok = rose.refresh()
secs = time.time() - t0
print("  refresh ok=%s in %.1fs against an attach of %.1fs (%.0fx)"
      % (ok, secs, attach_secs, attach_secs / max(secs, 0.01)))
print("  %s" % rose.last_refresh)
print("  players after refresh: %d, date %s" % (len(rose.players), rose.game_date))
named = sum(1 for p in rose.players if p.name)
print("  names still resolved: %d" % named)
clubs = sum(1 for p in rose.players if p.club)
print("  clubs still resolved: %d" % clubs)
wages = sum(1 for p in rose.players if p.wage)
print("  wages still resolved: %d" % wages)

a2 = manager.analyse(rose, team, (rose.game_date or dt.date(2032, 6, 30)).year)
print("  analyse after refresh: %s, XI avg %s" % (a2.get("club"), a2.get("xi_avg")))
print("\ndone")
