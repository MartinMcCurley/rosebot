"""Job d3 - does any of today's work survive contact with the live save.

Four changes to check:
  1. the shape is derived from the tactic in memory, not from the Celtic
     constant, so Arsenal should be analysed as Arsenal
  2. Rangers and Celtic are run by humans and must not appear as selling clubs
  3. the meta score is what picks the team
  4. the instructions no longer repeat the tables
"""

import datetime as dt
import os
import sys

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
import tactic      # noqa: E402


def money(n):
    if not n:
        return "—"
    return "%.1fM" % (n / 1e6) if abs(n) >= 1e6 else "%.0fK" % (n / 1e3)


rose = engine.Rose()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
print("attached: %d players, %s" % (len(rose.players), rose.game_date))

team = None
for m in manager.managers(rose):
    if m["name"] == "Rose Bot" and m.get("team"):
        team, club = int(m["team"], 16), m["club"]
print("Rose Bot runs %s" % club)

a = manager.analyse(rose, team, (rose.game_date or dt.date(2032, 6, 30)).year)
if a.get("error"):
    raise SystemExit(a["error"])

print("\n=== shape ===")
print("  source      %s" % a["shape_source"])
print("  shape       %s" % a["shape_name"])
print("  slots       %s" % ", ".join(s["slot"] for s in a["shape"]))
print("  tactics readable:")
for t in a["tactics"]:
    print("     [%s] %-8s %2d slots  usable %-5s fit %-6s %s"
          % (t.get("index"), t.get("name"), t.get("count", 0), t.get("usable"),
             t.get("fit"), "<-- chosen" if t.get("active") else ""))

print("\n=== money and exclusions ===")
b = a.get("budget") or {}
print("  transfer budget %s   wage headroom %s/wk"
      % (money(b.get("transfer_budget")), money(b.get("wage_headroom"))))
print("  club reputation %s" % a.get("club_reputation"))
print("  human clubs excluded: %s" % (", ".join(a.get("human_clubs") or []) or "none"))

print("\n=== the XI the meta score picks ===")
print("  %-6s %-24s %6s %5s %-24s" % ("slot", "first choice", "meta", "CA", "backup"))
for s in a["shape"]:
    print("  %-6s %-24s %6s %5s %-24s"
          % (s["slot"], (s["name"] or "—")[:24], s["meta"], s["ca"] or "—",
             (s["backup"] or "nobody")[:24]))

print("\n=== targets ===")
selling = set()
for s in a["buys"]:
    print("  %s (%s):" % (s["slot"], s["need"]))
    for t in s["targets"]:
        selling.add(t["club"])
        print("     %-24s %-10s meta %5.1f CA %3d bid %-7s wage %-7s"
              % ((t["name"] or "?")[:24], (t["club"] or "-")[:10], t["meta"], t["ca"],
                 money(t["bid"]), money(t["wage"])))
for t in a["bargains"][:6]:
    selling.add(t["club"])
print("\n  clubs appearing as sellers: %d" % len(selling))
bad = [c for c in selling if c in (a.get("human_clubs") or [])]
print("  human-run clubs among them: %s" % (", ".join(bad) if bad else "NONE — correct"))

ins = manager.instructions(a)
print("\n=== instructions: %d cards ===" % len(ins))
for m in ins:
    print("  [%-9s] %s" % (m["kind"], m["title"]))
    print("             %s" % m["body"][:190])
kinds = [m["kind"] for m in ins]
for gone in ("sell", "loan", "bargain"):
    print("  %-8s cards: %d %s" % (gone, kinds.count(gone),
                                   "(correct, it is a table)" if not kinds.count(gone) else "<-- still duplicating"))
print("\ndone")
