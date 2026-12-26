"""Similarity engine -- pure, fully-tested functions (ROADMAP 4).

Nothing here touches the filesystem or config files: callers pass plain values, so this
module can be reused verbatim (or re-ported 1:1 to C#) in Phase 2. The only stateful
object is ``Calibrator``, which holds per-attribute universe statistics computed once
from the loaded players + legends and then used as a pure normaliser.

Pipeline (ROADMAP 4.1): filter by age -> restrict to same position group -> weighted
vectors -> score every legend -> rank -> gate on min_similarity. Scoring detail is in
4.2 with the calibration refinements from 4.5.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import Config, ScoringConfig
from .models import AttributeContribution, Legend, MatchResult, Player

NORM_MAX = 20.0  # FM attribute scale ceiling


# -- calibration --------------------------------------------------------------

@dataclass(frozen=True)
class AttrStats:
    lo: float
    hi: float
    mean: float
    std: float


@dataclass(frozen=True)
class Calibrator:
    """Per-attribute normaliser to [0, 1] (ROADMAP 4.5).

    - ``full_range``: ``value / 20`` (the 4.2 baseline).
    - ``effective_range``: per-attribute (or global) observed min-max scaling, with the
      fixed fallback band used only when an attribute's observed span is degenerate.
    - ``zscore``: standardise then squash to [0, 1] via a +/-3 sigma clamp.
    """

    mode: str
    per_attribute: bool
    fallback_min: float
    fallback_max: float
    min_span: float
    stats: dict[str, AttrStats]
    global_stats: AttrStats
    z_clamp: float = 3.0

    def normalize(self, attribute: str, value: float) -> float:
        if self.mode == "full_range":
            return _clip01(value / NORM_MAX)
        if self.mode == "zscore":
            st = self.stats.get(attribute)
            if st is None or st.std <= 1e-9:
                return 0.5
            z = (value - st.mean) / st.std
            return _clip01((z + self.z_clamp) / (2 * self.z_clamp))
        # effective_range
        st = self.stats.get(attribute) if self.per_attribute else self.global_stats
        lo, hi = self._span(st)
        if hi - lo <= 0:
            return 0.5
        return _clip01((value - lo) / (hi - lo))

    def _span(self, st: AttrStats | None) -> tuple[float, float]:
        if st is None or (st.hi - st.lo) < self.min_span:
            return self.fallback_min, self.fallback_max
        return st.lo, st.hi


def build_calibrator(
    scoring: ScoringConfig,
    players: list[Player],
    legends: list[Legend],
) -> Calibrator:
    """Compute universe statistics for calibration from all loaded players + legends."""
    er = scoring.effective_range
    buckets: dict[str, list[float]] = {}
    for p in players:
        for attr, v in p.attributes.items():
            if v is not None:
                buckets.setdefault(attr, []).append(float(v))
    for lg in legends:
        for attr, v in lg.attributes.items():
            buckets.setdefault(attr, []).append(float(v))

    stats = {attr: _stats(vals) for attr, vals in buckets.items()}
    pooled = [v for vals in buckets.values() for v in vals]
    global_stats = _stats(pooled) if pooled else AttrStats(1.0, 20.0, 10.0, 0.0)

    return Calibrator(
        mode=scoring.calibration,
        per_attribute=er.per_attribute,
        fallback_min=er.fallback_min,
        fallback_max=er.fallback_max,
        min_span=er.min_span,
        stats=stats,
        global_stats=global_stats,
    )


def _stats(vals: list[float]) -> AttrStats:
    n = len(vals)
    if n == 0:
        return AttrStats(1.0, 20.0, 10.0, 0.0)
    lo, hi = min(vals), max(vals)
    mean = sum(vals) / n
    var = sum((v - mean) ** 2 for v in vals) / n
    return AttrStats(lo=lo, hi=hi, mean=mean, std=math.sqrt(var))


# -- single-pair scoring ------------------------------------------------------

def score_pair(
    player_attrs: dict[str, float | None],
    legend_attrs: dict[str, float | None],
    weights: dict[str, float],
    calibrator: Calibrator,
    *,
    metric: str = "weighted_euclidean",
    min_known_weight_pct: float = 0.70,
) -> tuple[float, float, bool, list[AttributeContribution]]:
    """Score one player-vs-legend comparison over the group's weighted attribute set.

    Returns ``(similarity, known_weight_pct, sufficient_data, contributions)``.
    Missing dimensions (absent in either side) are dropped and the ``max_distance``
    denominator is rebuilt over the retained dimensions, so similarity stays in 0..1
    (ROADMAP 4.4).
    """
    total_weight = sum(weights.values())
    known = [
        a for a, w in weights.items()
        if player_attrs.get(a) is not None and legend_attrs.get(a) is not None
    ]
    known_weight = sum(weights[a] for a in known)
    known_pct = known_weight / total_weight if total_weight > 0 else 0.0

    if not known or known_pct < min_known_weight_pct:
        return 0.0, known_pct, False, []

    pv = {a: calibrator.normalize(a, float(player_attrs[a])) for a in known}
    lv = {a: calibrator.normalize(a, float(legend_attrs[a])) for a in known}

    if metric == "weighted_cosine":
        similarity = _weighted_cosine(pv, lv, weights, known)
    else:
        similarity = _weighted_euclidean(pv, lv, weights, known)

    contributions = _contributions(player_attrs, legend_attrs, pv, lv, weights, known)
    return similarity, known_pct, True, contributions


def _weighted_euclidean(pv, lv, weights, known) -> float:
    sq = sum(weights[a] * (pv[a] - lv[a]) ** 2 for a in known)
    max_sq = sum(weights[a] for a in known)  # per-attr max diff is 1 (values in [0,1])
    if max_sq <= 0:
        return 0.0
    distance = math.sqrt(sq)
    max_distance = math.sqrt(max_sq)
    return _clip01(1.0 - distance / max_distance)


def _weighted_cosine(pv, lv, weights, known) -> float:
    dot = sum(weights[a] * pv[a] * lv[a] for a in known)
    np = math.sqrt(sum(weights[a] * pv[a] ** 2 for a in known))
    nl = math.sqrt(sum(weights[a] * lv[a] ** 2 for a in known))
    if np <= 1e-12 or nl <= 1e-12:
        return 0.0
    return _clip01(dot / (np * nl))


def _contributions(player_attrs, legend_attrs, pv, lv, weights, known) -> list[AttributeContribution]:
    sq_total = sum(weights[a] * (pv[a] - lv[a]) ** 2 for a in known)
    out: list[AttributeContribution] = []
    for a in known:
        diff = abs(pv[a] - lv[a])
        sq = weights[a] * (pv[a] - lv[a]) ** 2
        out.append(
            AttributeContribution(
                attribute=a,
                player_value=float(player_attrs[a]),
                legend_value=float(legend_attrs[a]),
                weight=weights[a],
                support=weights[a] * (1.0 - diff),
                distance_share=(sq / sq_total) if sq_total > 0 else 0.0,
            )
        )
    return out


# -- ranking within a pool ----------------------------------------------------

def rank_pool(
    player: Player,
    pool: list[Legend],
    group: str,
    weights: dict[str, float],
    calibrator: Calibrator,
    scoring: ScoringConfig,
) -> list[MatchResult]:
    """Score and rank every legend in one group pool (descending similarity)."""
    results: list[MatchResult] = []
    for lg in pool:
        sim, known_pct, sufficient, contribs = score_pair(
            player.attributes, lg.attributes, weights, calibrator,
            metric=scoring.metric, min_known_weight_pct=scoring.min_known_weight_pct,
        )
        if not sufficient:
            continue
        results.append(
            MatchResult(
                legend_id=lg.id,
                legend_name=lg.name,
                legend_era=lg.era,
                tier=lg.tier,
                min_pa=max(scoring.min_pa, lg.min_pa if lg.min_pa is not None
                           else scoring.tier_floors[lg.tier]),
                reference_kind=lg.reference_kind,
                source=lg.source,
                sourced_youth=lg.sourced_youth,
                group=group,
                similarity=sim,
                known_weight_pct=known_pct,
                age_gap=_age_gap(player, lg),
                sufficient_data=True,
                contributions=contribs,
            )
        )

    n = len(results)
    results.sort(key=lambda r: (-r.similarity, r.legend_id))
    for i, r in enumerate(results):
        r.rank = i + 1
        r.pool_size = n
        # Percentile within the pool; vacuous for n<=1 (sole candidate).
        r.percentile = None if n <= 1 else round(100.0 * (n - (i + 1)) / (n - 1), 1)
    return results


def _age_gap(player: Player, legend: Legend) -> int | None:
    if player.age is None or legend.snapshot_age is None:
        return None
    return player.age - legend.snapshot_age


# -- whole-player evaluation --------------------------------------------------

@dataclass
class PlayerEvaluation:
    player: Player
    age_eligible: bool
    note: str = ""
    best: MatchResult | None = None
    strong_match: bool = False
    group_results: dict[str, list[MatchResult]] = field(default_factory=dict)
    # 0..100 -- where this player's best similarity ranks among all evaluated players.
    squad_percentile: float | None = None
    runner_up: MatchResult | None = None
    margin: float | None = None
    credible_pool_size: int = 0

    @property
    def thin_pool(self) -> bool:
        return self.best is not None and self.best.pool_size < self._min_pool

    _min_pool: int = 2


def is_age_eligible(player: Player, scoring: ScoringConfig) -> bool:
    if player.age is None:
        return not player.checks_potential  # legacy similarity-only tables may omit age
    return scoring.min_age <= player.age <= scoring.max_age


def evaluate_player(
    player: Player,
    legends: list[Legend],
    config: Config,
    calibrator: Calibrator,
) -> PlayerEvaluation:
    scoring = config.scoring
    if not is_age_eligible(player, scoring):
        note = "age unknown" if player.age is None else "filtered: age outside window"
        return PlayerEvaluation(player, age_eligible=False, note=note)
    if player.checks_potential:
        pa = player.potential_ability
        if type(pa) is not int or not 1 <= pa <= 200:
            return PlayerEvaluation(player, age_eligible=True, note="potential ability unknown")
        if pa < scoring.min_pa:
            return PlayerEvaluation(player, age_eligible=True, note="filtered: PA below minimum")
    if not player.groups:
        return PlayerEvaluation(player, age_eligible=True, note="position unmapped")

    pool = [lg for lg in legends if lg.position_group in player.groups
            and not (lg.player_key and lg.player_key == player.key)]
    # Self-comparisons cannot be excluded for a legacy table without a career key.
    credible = [lg for lg in pool if lg.sourced_youth and (lg.reference_kind != "career" or player.key)]
    group_results = _rank_groups(player, credible, config, calibrator)
    has_credible = bool(group_results)
    if not has_credible:
        group_results = _rank_groups(player, pool, config, calibrator)
    ev = PlayerEvaluation(player, age_eligible=True, group_results=group_results)
    ev._min_pool = scoring.min_pool_for_confident

    ranked = sorted((r for matches in group_results.values() for r in matches),
                    key=lambda r: (-r.similarity, r.legend_id))
    if not ranked:
        ev.note = "insufficient data" if pool else "no legends in position group"
        return ev
    best = ranked[0]
    ev.best = best
    ev.credible_pool_size = best.pool_size if has_credible else 0
    if len(ranked) >= 2:
        ev.runner_up = ranked[1]
        ev.margin = best.similarity - ev.runner_up.similarity
    if best.similarity < scoring.min_similarity:
        ev.note = "no strong comparison"
    elif player.potential_ability is None:
        ev.note = "similarity only"
    elif player.potential_ability < best.min_pa:
        ev.note = f"below legend PA floor ({best.min_pa})"
    elif not has_credible:
        ev.note = "requires a sourced youth reference"
    elif ev.thin_pool:
        ev.note = "too few comparable references"
    elif ev.margin is None or ev.margin + 1e-12 < scoring.min_winner_margin:
        ev.note = "no clear winner"
    else:
        ev.strong_match = True
    return ev


def _rank_groups(player: Player, pool: list[Legend], config: Config,
                 calibrator: Calibrator) -> dict[str, list[MatchResult]]:
    groups = {}
    for group in player.groups:
        references = [lg for lg in pool if lg.position_group == group]
        if references:
            attrs = config.namespace.attributes_for_group(group)
            weights = config.weights.vector(group, attrs)
            ranked = rank_pool(player, references, group, weights, calibrator, config.scoring)
            if ranked:
                groups[group] = ranked
    return groups


def _headline_order(ev: PlayerEvaluation) -> tuple:
    p = ev.player
    # Archive rows always carry a unique career key. Tabular imports can omit it.
    return (-ev.best.similarity, -ev.margin, p.key, p.name.casefold(), p.name, p.club,
            p.age, p.position_raw, p.potential_ability, tuple(sorted(p.known_attributes().items())))


def apply_label_cap(evaluations: list[PlayerEvaluation], scoring: ScoringConfig) -> None:
    """Allocate headlines among all independently qualifying prospects for one capture."""
    winners: dict[str, list[PlayerEvaluation]] = {}
    for ev in evaluations:
        if ev.strong_match:
            winners.setdefault(ev.best.legend_id, []).append(ev)
    for contenders in winners.values():
        if len(contenders) <= scoring.max_labels_per_legend:
            continue
        contenders.sort(key=_headline_order)
        keep = scoring.max_labels_per_legend
        # A legacy table can repeat an identical row without a stable identity.
        # Withhold an unresolved boundary tie instead of using file order to decide.
        cutoff = _headline_order(contenders[keep])
        while keep and _headline_order(contenders[keep - 1]) == cutoff:
            keep -= 1
        for ev in contenders[keep:]:
            ev.strong_match = False
            ev.note = f"legend headline limit ({scoring.max_labels_per_legend})"


def evaluate_all(
    players: list[Player],
    legends: list[Legend],
    config: Config,
    *,
    calibrator: Calibrator | None = None,
) -> list[PlayerEvaluation]:
    """Evaluate every player; attaches squad-relative percentile of the best match.

    The squad percentile is the cross-player discriminator (ROADMAP 4.5): it answers
    "which players have the strongest comps", independent of absolute score compression.
    """
    if calibrator is None:
        credible = [lg for lg in legends if lg.sourced_youth]
        calibrator = build_calibrator(config.scoring, players, credible or legends)
    evals = [evaluate_player(p, legends, config, calibrator) for p in players]
    apply_label_cap(evals, config.scoring)

    scored = [e for e in evals if e.best is not None]
    sims = sorted(e.best.similarity for e in scored)
    m = len(sims)
    if m > 1:
        for e in scored:
            below = sum(1 for s in sims if s < e.best.similarity)
            e.squad_percentile = round(100.0 * below / (m - 1), 1)
    elif m == 1:
        scored[0].squad_percentile = None
    return evals


def _clip01(x: float) -> float:
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x
