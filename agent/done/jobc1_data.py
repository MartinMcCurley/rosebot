"""Job c1 - dump everything the comparison page needs, as JSON.

The open question after b9 is compression: the meta score is deliberately
independent of current ability, so the thing to look at is how far the two
actually diverge, and whether the divergence is signal or noise.
"""

import datetime as dt
import json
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
import weights     # noqa: E402
import memkit as mk  # noqa: E402

rose = engine.Rose()
if not rose.attach():
    raise SystemExit("attach failed: %s" % rose.error)
today = rose.game_date or dt.date(2025, 6, 30)

team = None
for m in manager.managers(rose):
    if m["club"] == "Celtic":
        team = int(m["team"], 16)
squad = [p for p in rose.players if p.team_addr == team]
print("Celtic squad %d, game date %s" % (len(squad), today))


def age_of(p):
    if not p.dob:
        return None
    return today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))


def ca_rating(p, slot):
    """The old ranking: ability, familiarity, and a role nudge of at most 10%."""
    fam = manager._fam_factor(manager.familiarity(p, slot[3]))
    suit = 0.80 + 0.20 * min(1.5, engine.role_score(p, slot[4]) / 12.0)
    return (p.ca or 0) * fam * suit


def chart_with(squad, rate, levels=2):
    """manager.depth_chart, but with the ranking function passed in."""
    used = set()
    chart = {s[0]: [] for s in manager.SHAPE}
    for level in range(levels):
        order = sorted(manager.SHAPE, key=lambda s: sum(
            1 for p in squad if manager.eligible(p, s[3], 10)))
        for slot in order:
            best, score = None, -1.0
            for p in squad:
                if p.address in used or not p.name or not manager.attributes_loaded(p):
                    continue
                if not manager.eligible(p, slot[3], 10):
                    continue
                v = rate(p, slot)
                if v > score:
                    best, score = p, v
            if best is not None:
                used.add(best.address)
                chart[slot[0]].append(best)
    return chart


new_chart = chart_with(squad, manager.slot_rating)
old_chart = chart_with(squad, ca_rating)

rows = []
for slot in manager.SHAPE:
    sid = slot[0]
    n = new_chart[sid][0] if new_chart[sid] else None
    o = old_chart[sid][0] if old_chart[sid] else None
    rows.append({
        "slot": sid, "role": slot[4], "pos": manager.slot_position(slot),
        "new": None if not n else {
            "name": n.name, "ca": n.ca, "age": age_of(n),
            "meta": round(manager.slot_fit(n, slot), 1),
            "legacy": round(engine.role_score(n, slot[4]), 1),
            "fam": manager.familiarity(n, slot[3])},
        "old": None if not o else {
            "name": o.name, "ca": o.ca, "age": age_of(o),
            "meta": round(manager.slot_fit(o, slot), 1),
            "legacy": round(engine.role_score(o, slot[4]), 1),
            "fam": manager.familiarity(o, slot[3])},
    })

people = []
for p in squad:
    if not p.name or not manager.attributes_loaded(p):
        continue
    pos, meta = engine.best_position(p)
    people.append({
        "name": p.name, "ca": p.ca, "pa": p.pa, "age": age_of(p),
        "pos": pos, "meta": round(meta, 1),
        "natural": "/".join(p.natural_positions) or "-",
        "person": {a: p.attributes.get(a) for a in
                   ["Adaptability", "Ambition", "Loyalty", "Pressure",
                    "Professionalism", "Sportsmanship", "Temperament", "Controversy"]},
        "flags": engine.filter_fails(p),
        "wage": p.wage, "value": p.value,
    })
people.sort(key=lambda r: -r["meta"])

# meta against CA across the whole save, for the scatter
scatter = []
for p in rose.players:
    if not manager.attributes_loaded(p) or not p.ca:
        continue
    pos, meta = engine.best_position(p)
    scatter.append([p.ca, round(meta, 1), pos])
    if len(scatter) >= 6000:
        break

out = {
    "generated": str(dt.datetime.now()),
    "game_date": str(today),
    "budget": rose.finance(team),
    "club_reputation": manager.squad_reputation(squad),
    "chart": rows,
    "squad": people,
    "scatter": scatter,
    "weights": weights.POSITION_WEIGHTS,
    "gk_weights": weights.GK_WEIGHTS,
    "filters": {k: list(v) for k, v in weights.FILTERS.items()},
}
path = os.path.join(mk.RESULTS, "c1_data.json")
json.dump(out, open(path, "w", encoding="utf-8"), indent=1, default=str)
print("wrote", path)
print("squad rows %d, scatter %d" % (len(people), len(scatter)))
print("\nmeta range in squad: %.1f to %.1f" % (people[-1]["meta"], people[0]["meta"]))
for r in people[:6] + people[-4:]:
    print("  %-24s CA %3d  meta %5.1f  %s" % (r["name"][:24], r["ca"], r["meta"], r["pos"]))
