"""Output rendering: console table, CSV, and a readable HTML report.

The report leads with the discriminating signals (rank/percentile, pool size, the
winning group) and treats the raw similarity % as secondary, per ROADMAP 4.5.
"""

from __future__ import annotations

import csv
import html
from pathlib import Path

from .config import Config
from .engine import PlayerEvaluation
from .models import MatchResult


def _status(ev: PlayerEvaluation) -> str:
    if not ev.age_eligible:
        return "age unknown" if ev.player.age is None else "filtered: age"
    if ev.note in ("position unmapped", "no legends in position group", "insufficient data"):
        return ev.note
    if ev.best is None:
        return ev.note or "no comparison"
    return "match" if ev.strong_match else ev.note


def _headline(ev: PlayerEvaluation) -> str:
    if ev.best is None:
        return _status(ev)
    if ev.strong_match:
        return f"The Next {ev.best.legend_name}"
    return f"Closest style: {ev.best.legend_name} ({ev.note})"


def top_drivers(result: MatchResult, n: int = 3) -> list:
    """The attributes that most drove the match (high weight + agreement)."""
    return sorted(result.contributions, key=lambda c: c.support, reverse=True)[:n]


def biggest_difference(result: MatchResult | None) -> str:
    if not result:
        return ""
    difference = max(result.contributions, key=lambda c: c.distance_share, default=None)
    if difference is None or difference.distance_share <= 0:
        return ""
    return f"{difference.attribute} {difference.player_value:g} vs {difference.legend_value:g}"


def alternatives(ev: PlayerEvaluation, n: int) -> list[MatchResult]:
    """Top-N other matches across all of the player's groups, excluding the best."""
    flat: list[MatchResult] = [r for results in ev.group_results.values() for r in results]
    flat.sort(key=lambda r: r.similarity, reverse=True)
    out = [r for r in flat if not (ev.best and r.legend_id == ev.best.legend_id and r.group == ev.best.group)]
    return out[:n]


def _thin_caveat(ev: PlayerEvaluation, config: Config) -> str:
    if ev.best and ev.best.pool_size < config.scoring.min_pool_for_confident:
        return f" [thin reference pool: n={ev.best.pool_size}]"
    return ""


# -- console -----------------------------------------------------------------

def format_console(evals: list[PlayerEvaluation], config: Config) -> str:
    matched = sum(1 for e in evals if e.best is not None and e.strong_match)
    lines: list[str] = []
    lines.append(f"The Next... - {matched}/{len(evals)} players with a strong match\n")
    for ev in evals:
        groups = "/".join(ev.player.groups) if ev.player.groups else "?"
        age = ev.player.age if ev.player.age is not None else "?"
        pa = ev.player.potential_ability
        potential = f", PA {pa if pa is not None else '?'}" if ev.player.checks_potential else ""
        head = f"{ev.player.name} ({age}, {groups}{potential})"
        if ev.best is None:
            lines.append(f"{head:<34} {_headline(ev)}")
            continue
        b = ev.best
        pct = f"{b.similarity_pct:.1f}%"
        pcl = f"squad p{ev.squad_percentile:g}" if ev.squad_percentile is not None else "squad p-"
        caveat = _thin_caveat(ev, config)
        lines.append(
            f"{head:<34} {_headline(ev):<28} {pct:>6}  as {b.group:<4} "
            f"pool {b.pool_size}  {pcl}{caveat}"
        )
        drivers = ", ".join(
            f"{c.attribute} {c.player_value:g} vs {c.legend_value:g}" for c in top_drivers(b)
        )
        if drivers:
            lines.append(f"{'':<34}   drivers: {drivers}")
        difference = biggest_difference(b)
        if difference:
            lines.append(f"{'':<34}   biggest weighted difference: {difference}")
        lead = f", lead {ev.margin * 100:.1f} percentage points" if ev.margin is not None else ""
        lines.append(f"{'':<34}   {b.tier.replace('_', ' ')}, requires PA {b.min_pa}{lead}")
        if b.legend_era:
            lines.append(f"{'':<34}   reference: {b.legend_era}")
        if b.source:
            lines.append(f"{'':<34}   source: {b.source}")
        alts = alternatives(ev, config.scoring.top_n)
        if alts:
            alt_txt = ", ".join(f"{a.legend_name} {a.similarity_pct:.1f}% ({a.group})" for a in alts)
            lines.append(f"{'':<34}   also: {alt_txt}")
    return "\n".join(lines) + "\n"


# -- CSV ---------------------------------------------------------------------

CSV_COLUMNS = [
    "Player", "Age", "Position", "Groups", "Status", "BestLegend", "WinningGroup",
    "Similarity%", "KnownWeight%", "PoolSize", "Rank", "PoolPercentile",
    "SquadPercentile", "AgeGap", "ThinPool", "TopDrivers", "Alternatives",
    "PA", "MinimumPA", "ComparisonMode", "LegendEra", "UID", "Club", "Label",
    "Tier", "LegendMinimumPA", "CrediblePoolSize", "RunnerUp", "LeadPoints",
    "BiggestDifference", "ReferenceKind", "ReferenceSource",
]


def write_csv(evals: list[PlayerEvaluation], path: str | Path, config: Config) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        for ev in evals:
            b = ev.best
            drivers = "; ".join(
                f"{c.attribute} {c.player_value:g}v{c.legend_value:g}" for c in top_drivers(b)
            ) if b else ""
            alts = "; ".join(
                f"{a.legend_name} {a.similarity_pct:.1f}% ({a.group})"
                for a in alternatives(ev, config.scoring.top_n)
            ) if b else ""
            thin = "yes" if (b and b.pool_size < config.scoring.min_pool_for_confident) else ""
            w.writerow([
                ev.player.name,
                ev.player.age if ev.player.age is not None else "",
                ev.player.position_raw,
                "/".join(ev.player.groups),
                _status(ev),
                b.legend_name if b else "",
                b.group if b else "",
                f"{b.similarity_pct:.1f}" if b else "",
                f"{b.known_weight_pct * 100:.0f}" if b else "",
                b.pool_size if b else "",
                b.rank if b else "",
                "" if (not b or b.percentile is None) else f"{b.percentile:g}",
                "" if ev.squad_percentile is None else f"{ev.squad_percentile:g}",
                "" if (not b or b.age_gap is None) else b.age_gap,
                thin,
                drivers,
                alts,
                ev.player.potential_ability,
                config.scoring.min_pa if ev.player.checks_potential else "",
                "age and PA" if ev.player.checks_potential else "similarity only",
                b.legend_era if b else "",
                ev.player.uid, ev.player.club, _headline(ev) if ev.strong_match else "",
                b.tier if b else "", b.min_pa if b else "", ev.credible_pool_size,
                ev.runner_up.legend_name if ev.runner_up else "",
                f"{ev.margin * 100:.2f}" if ev.margin is not None else "",
                biggest_difference(b), b.reference_kind if b else "", b.source if b else "",
            ])


# -- HTML --------------------------------------------------------------------

def write_html(evals: list[PlayerEvaluation], path: str | Path, config: Config, *, meta: dict) -> None:
    from jinja2 import Environment

    env = Environment(autoescape=True)
    template = env.from_string(_HTML_TEMPLATE)
    ordered = sorted(evals, key=lambda ev: (
        not ev.strong_match, -(ev.best.similarity if ev.best else 0), ev.player.name
    ))
    cards = [_card_context(ev, config) for ev in ordered]
    matched = sum(1 for e in evals if e.best is not None and e.strong_match)
    rendered = template.render(cards=cards, matched=matched, total=len(evals), meta=meta)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(rendered, encoding="utf-8")


def _card_context(ev: PlayerEvaluation, config: Config) -> dict:
    b = ev.best
    return {
        "name": ev.player.name,
        "age": ev.player.age,
        "pa": ev.player.potential_ability,
        "checks_potential": ev.player.checks_potential,
        "groups": "/".join(ev.player.groups) if ev.player.groups else "?",
        "position_raw": ev.player.position_raw,
        "status": _status(ev),
        "headline": _headline(ev),
        "strong": bool(b and ev.strong_match),
        "has_best": b is not None,
        "era": b.legend_era if b else "",
        "source": b.source if b else "",
        "tier": b.tier.replace("_", " ") if b else "",
        "floor": b.min_pa if b else None,
        "lead": f"{ev.margin * 100:.2f}" if ev.margin is not None else "",
        "difference": biggest_difference(b),
        "similarity": f"{b.similarity_pct:.1f}" if b else "",
        "group": b.group if b else "",
        "pool_size": b.pool_size if b else 0,
        "rank": b.rank if b else "",
        "pool_percentile": ("" if (not b or b.percentile is None) else f"{b.percentile:g}"),
        "squad_percentile": ("" if ev.squad_percentile is None else f"{ev.squad_percentile:g}"),
        "known_weight": f"{b.known_weight_pct * 100:.0f}" if b else "",
        "age_gap": ("" if (not b or b.age_gap is None) else b.age_gap),
        "thin": bool(b and b.pool_size < config.scoring.min_pool_for_confident),
        "drivers": [
            {"attr": c.attribute, "p": f"{c.player_value:g}", "l": f"{c.legend_value:g}",
             "w": f"{c.weight:g}"}
            for c in (top_drivers(b) if b else [])
        ],
        "alts": [
            {"name": a.legend_name, "sim": f"{a.similarity_pct:.1f}", "group": a.group}
            for a in alternatives(ev, config.scoring.top_n)
        ],
    }


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>The Next... — match report</title>
<style>
  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem auto;
         max-width: 60rem; color: #1c2024; background: #fafafa; }
  h1 { margin-bottom: .2rem; }
  .sub { color: #6b7280; margin-top: 0; }
  .card { background: #fff; border: 1px solid #e5e7eb; border-radius: 10px;
          padding: 1rem 1.2rem; margin: .8rem 0; }
  .card.strong { border-left: 5px solid #16a34a; }
  .card.weak { border-left: 5px solid #d1d5db; }
  .headline { font-size: 1.15rem; font-weight: 650; }
  .who { color: #6b7280; font-weight: 400; font-size: .95rem; }
  .metrics { margin: .5rem 0; font-size: .92rem; }
  .metrics span { display: inline-block; background: #f3f4f6; border-radius: 6px;
                  padding: .15rem .5rem; margin-right: .4rem; }
  .lead { background: #ecfdf5 !important; font-weight: 600; }
  .thin { background: #fef3c7 !important; color: #92400e; }
  table { border-collapse: collapse; width: 100%; font-size: .9rem; margin-top: .4rem; }
  th, td { text-align: left; padding: .25rem .5rem; border-bottom: 1px solid #f0f0f0; }
  .alts { color: #374151; font-size: .9rem; margin-top: .4rem; }
  .muted { color: #9ca3af; }
  footer { color: #9ca3af; font-size: .82rem; margin-top: 2rem; }
</style></head><body>
<h1>The Next&hellip;</h1>
<p class="sub">{{ matched }}/{{ total }} players with a strong match &middot;
  metric: {{ meta.metric }} &middot; calibration: {{ meta.calibration }} &middot;
  threshold: {{ meta.min_similarity }}</p>

{% for c in cards %}
<div class="card {{ 'strong' if c.strong else 'weak' }}">
  <div class="headline">{{ c.headline }}
    <span class="who">&mdash; {{ c.name }} ({{ c.age if c.age is not none else '?' }},
      {{ c.groups }}{% if c.position_raw %}, &ldquo;{{ c.position_raw }}&rdquo;{% endif %}{% if c.checks_potential %}, PA {{ c.pa if c.pa is not none else '?' }}{% endif %})</span>
  </div>
  {% if c.has_best %}
  {% if c.era %}<div class="alts">Reference: {{ c.era }}</div>{% endif %}
  {% if c.source %}<div class="alts">Source: {{ c.source }}</div>{% endif %}
  <div class="metrics">
    <span class="lead">similarity {{ c.similarity }}%</span>
    <span>as {{ c.group }}</span>
    <span class="{{ 'thin' if c.thin else '' }}">pool {{ c.pool_size }}{% if c.thin %} &mdash; thin reference pool{% endif %}</span>
    {% if c.pool_percentile != '' %}<span>pool p{{ c.pool_percentile }}</span>{% endif %}
    {% if c.squad_percentile != '' %}<span>squad p{{ c.squad_percentile }}</span>{% endif %}
    <span>known {{ c.known_weight }}%</span>
    <span>{{ c.tier }} &middot; PA {{ c.floor }}+</span>
    {% if c.lead %}<span>lead {{ c.lead }} percentage points</span>{% endif %}
    {% if c.age_gap != '' %}<span>age gap {{ c.age_gap }}</span>{% endif %}
  </div>
  {% if c.drivers %}
  <table>
    <tr><th>Driving attribute</th><th>Player</th><th>Legend</th><th>Weight</th></tr>
    {% for d in c.drivers %}
    <tr><td>{{ d.attr }}</td><td>{{ d.p }}</td><td>{{ d.l }}</td><td>{{ d.w }}</td></tr>
    {% endfor %}
  </table>
  {% endif %}
  {% if c.difference %}<div class="alts">Biggest weighted difference: {{ c.difference }}</div>{% endif %}
  {% if c.alts %}
  <div class="alts">also like:
    {% for a in c.alts %}{{ a.name }} {{ a.sim }}% ({{ a.group }}){% if not loop.last %}, {% endif %}{% endfor %}
  </div>
  {% endif %}
  {% else %}
  <div class="alts muted">{{ c.status }}</div>
  {% endif %}
</div>
{% endfor %}

<footer>{% if meta.calibration == 'full_range' %}Similarity uses the fixed FM attribute scale.
{% else %}Similarity depends on the selected cohort and calibration.
{% endif %}Scouting notes show the closest style when a headline cannot be awarded.</footer>
</body></html>
"""
