"""Tests for the similarity engine (ROADMAP 4). Pure functions -> mostly synthetic."""

from __future__ import annotations

import pytest

from next_mod.config import Config
from next_mod.engine import (
    AttrStats,
    Calibrator,
    build_calibrator,
    evaluate_all,
    evaluate_player,
    is_age_eligible,
    rank_pool,
    score_pair,
)
from next_mod.loaders import load_legends, load_players
from next_mod.models import Legend, Player


# -- helpers -----------------------------------------------------------------

def full_cal() -> Calibrator:
    return Calibrator("full_range", True, 1.0, 20.0, 2.0, {}, AttrStats(1, 20, 10, 0))


def eff_cal(stats: dict[str, AttrStats]) -> Calibrator:
    return Calibrator("effective_range", True, 1.0, 20.0, 2.0, stats, AttrStats(1, 20, 10, 0))


@pytest.fixture(scope="module")
def config(config_dir):
    return Config.from_dir(config_dir)


# -- calibration -------------------------------------------------------------

def test_full_range_normalize():
    c = full_cal()
    assert c.normalize("Pace", 20) == 1.0
    assert c.normalize("Pace", 10) == 0.5
    assert c.normalize("Pace", 0) == 0.0


def test_effective_range_per_attribute_spreads():
    c = eff_cal({"Marking": AttrStats(lo=10, hi=16, mean=13, std=2)})
    assert c.normalize("Marking", 10) == 0.0
    assert c.normalize("Marking", 16) == 1.0
    assert c.normalize("Marking", 13) == 0.5


def test_effective_range_degenerate_span_uses_fallback():
    # span (12->13) = 1 < min_span (2) -> fallback band [1,20]
    c = eff_cal({"Flair": AttrStats(lo=12, hi=13, mean=12.5, std=0.5)})
    assert c.normalize("Flair", 12) == pytest.approx((12 - 1) / 19)


def test_zscore_normalize_clamps():
    c = Calibrator("zscore", True, 1, 20, 2, {"Pace": AttrStats(1, 20, 10, 2)}, AttrStats(1, 20, 10, 2))
    assert c.normalize("Pace", 10) == 0.5            # at the mean
    assert c.normalize("Pace", 100) == 1.0           # far above -> clamped
    assert c.normalize("Pace", -100) == 0.0          # far below -> clamped


def test_zscore_zero_std_is_neutral():
    c = Calibrator("zscore", True, 1, 20, 2, {"Pace": AttrStats(10, 10, 10, 0)}, AttrStats(1, 20, 10, 0))
    assert c.normalize("Pace", 10) == 0.5


def test_build_calibrator_from_universe():
    players = [Player("P", 18, "D (C)", ["DC"], {"Marking": 12, "Pace": 14})]
    legends = [Legend("l", "L", "DC", 18, "", {"Marking": 16, "Pace": 10})]
    c = build_calibrator(_scoring(), players, legends)
    assert c.stats["Marking"].lo == 12 and c.stats["Marking"].hi == 16
    assert c.stats["Pace"].lo == 10 and c.stats["Pace"].hi == 14


def _scoring():
    # default scoring config object
    from next_mod.config import ScoringConfig
    return ScoringConfig()


# -- score_pair --------------------------------------------------------------

def test_identical_profiles_score_one():
    attrs = {"Tackling": 15, "Marking": 14, "Pace": 13}
    w = {"Tackling": 1.0, "Marking": 1.0, "Pace": 1.0}
    sim, pct, ok, contribs = score_pair(attrs, dict(attrs), w, full_cal(), min_known_weight_pct=0.0)
    assert ok is True
    assert sim == pytest.approx(1.0)
    assert pct == pytest.approx(1.0)
    assert len(contribs) == 3


def test_opposite_extremes_score_low():
    w = {"Tackling": 1.0}
    sim, _, _, _ = score_pair({"Tackling": 20}, {"Tackling": 1}, w, full_cal(), min_known_weight_pct=0.0)
    assert sim < 0.1


def test_missing_dimensions_dropped_and_denominator_rebuilt():
    # Player missing Pace; identical on the rest -> still 1.0, similarity stays in 0..1.
    w = {"Tackling": 1.0, "Marking": 1.0, "Pace": 2.0}
    player = {"Tackling": 15, "Marking": 14, "Pace": None}
    legend = {"Tackling": 15, "Marking": 14, "Pace": 12}
    sim, pct, ok, contribs = score_pair(player, legend, w, full_cal(), min_known_weight_pct=0.5)
    assert ok is True
    assert sim == pytest.approx(1.0)         # in-range, not >1
    assert pct == pytest.approx(2.0 / 4.0)   # known weight 2 of total 4
    assert {c.attribute for c in contribs} == {"Tackling", "Marking"}


def test_insufficient_data_flagged():
    w = {"Tackling": 1.0, "Marking": 1.0, "Pace": 8.0}
    player = {"Tackling": 15, "Marking": 14, "Pace": None}  # only 2/10 weight known
    legend = {"Tackling": 15, "Marking": 14, "Pace": 12}
    sim, pct, ok, contribs = score_pair(player, legend, w, full_cal(), min_known_weight_pct=0.7)
    assert ok is False
    assert sim == 0.0
    assert contribs == []


def test_cosine_identical_is_one():
    attrs = {"Vision": 16, "Passing": 17}
    w = {"Vision": 1.0, "Passing": 1.0}
    sim, _, _, _ = score_pair(attrs, dict(attrs), w, full_cal(),
                              metric="weighted_cosine", min_known_weight_pct=0.0)
    assert sim == pytest.approx(1.0)


def test_cosine_is_shape_only():
    # Same direction, different magnitude -> cosine ~1 (documented shape-only behaviour).
    w = {"Vision": 1.0, "Passing": 1.0}
    sim, _, _, _ = score_pair({"Vision": 4, "Passing": 8}, {"Vision": 8, "Passing": 16},
                              w, full_cal(), metric="weighted_cosine", min_known_weight_pct=0.0)
    assert sim == pytest.approx(1.0, abs=1e-6)


def test_contributions_support_and_share():
    w = {"Tackling": 2.0, "Finishing": 1.0}
    player = {"Tackling": 18, "Finishing": 6}
    legend = {"Tackling": 18, "Finishing": 14}
    _, _, _, contribs = score_pair(player, legend, w, full_cal(), min_known_weight_pct=0.0)
    by = {c.attribute: c for c in contribs}
    # Tackling agrees exactly -> high support, ~0 distance share.
    assert by["Tackling"].support > by["Finishing"].support
    assert by["Tackling"].distance_share == pytest.approx(0.0)
    assert by["Finishing"].distance_share == pytest.approx(1.0)
    assert by["Tackling"].player_value == 18  # raw value preserved


def test_effective_range_more_discriminating_than_full_range():
    # A narrow-band pair: effective_range spreads the difference, lowering similarity.
    w = {"Marking": 1.0}
    stats = {"Marking": AttrStats(lo=10, hi=16, mean=13, std=2)}
    full_sim, _, _, _ = score_pair({"Marking": 14}, {"Marking": 16}, w, full_cal(), min_known_weight_pct=0.0)
    eff_sim, _, _, _ = score_pair({"Marking": 14}, {"Marking": 16}, w, eff_cal(stats), min_known_weight_pct=0.0)
    assert eff_sim < full_sim


# -- position weighting changes the winner (acceptance criterion) ------------

def test_position_weighting_changes_winner():
    player = {"Tackling": 18, "Finishing": 10, "Pace": 10}
    defender = {"Tackling": 18, "Finishing": 2, "Pace": 2}    # matches the high-weight attr
    attacker = {"Tackling": 10, "Finishing": 10, "Pace": 10}  # closer overall when flat

    flat = {"Tackling": 1.0, "Finishing": 1.0, "Pace": 1.0}
    dc_weights = {"Tackling": 5.0, "Finishing": 1.0, "Pace": 1.0}

    def sim(legend, w):
        return score_pair(player, legend, w, full_cal(), min_known_weight_pct=0.0)[0]

    # Flat weighting: the attacker is the closer profile.
    assert sim(attacker, flat) > sim(defender, flat)
    # Position weighting (defensive): the defender wins.
    assert sim(defender, dc_weights) > sim(attacker, dc_weights)


# -- rank_pool ---------------------------------------------------------------

def test_rank_pool_orders_and_assigns_percentile():
    player = Player("P", 18, "D (C)", ["DC"], {"Tackling": 18, "Marking": 18})
    w = {"Tackling": 1.0, "Marking": 1.0}
    pool = [
        Legend("near", "Near", "DC", 18, "", {"Tackling": 18, "Marking": 17}),
        Legend("mid", "Mid", "DC", 18, "", {"Tackling": 14, "Marking": 13}),
        Legend("far", "Far", "DC", 18, "", {"Tackling": 4, "Marking": 3}),
    ]
    results = rank_pool(player, pool, "DC", w, full_cal(), _scoring_no_floor())
    assert [r.legend_id for r in results] == ["near", "mid", "far"]
    assert [r.rank for r in results] == [1, 2, 3]
    assert results[0].pool_size == 3
    assert results[0].percentile == 100.0
    assert results[-1].percentile == 0.0


def test_rank_pool_single_legend_percentile_none():
    player = Player("P", 18, "D (C)", ["DC"], {"Tackling": 18, "Marking": 18})
    w = {"Tackling": 1.0, "Marking": 1.0}
    pool = [Legend("only", "Only", "DC", 18, "", {"Tackling": 17, "Marking": 17})]
    results = rank_pool(player, pool, "DC", w, full_cal(), _scoring_no_floor())
    assert results[0].pool_size == 1
    assert results[0].percentile is None


def _scoring_no_floor():
    from next_mod.config import ScoringConfig
    return ScoringConfig(min_known_weight_pct=1e-9)


# -- age eligibility ---------------------------------------------------------

@pytest.mark.parametrize("age,ok", [(14, False), (15, True), (20, True), (21, False), (None, True)])
def test_is_age_eligible(age, ok):
    from next_mod.config import ScoringConfig
    p = Player("X", age, "D (C)", ["DC"], {})
    assert is_age_eligible(p, ScoringConfig()) is ok


# -- whole-player evaluation on real sample data -----------------------------

@pytest.fixture(scope="module")
def sample(config, config_dir):
    data = config_dir.parent / "data"
    players = load_players(data / "players.sample.csv", config).players
    legends = load_legends(data / "legends.sample.json", config).legends
    return players, legends


def test_evaluate_all_sample_matches(config, sample):
    players, legends = sample
    evals = {e.player.name: e for e in evaluate_all(players, legends, config)}

    marco = evals["Marco Bianchi"]
    assert marco.best.group == "DC"
    assert marco.best.legend_id in {"maldini_paolo", "nesta_alessandro"}
    assert marco.best.pool_size == 2
    assert marco.strong_match is False
    assert marco.note == "similarity only"

    junior = evals["Junior Santos"]
    assert junior.best.group == "ST"
    assert junior.best.legend_id in {"ronaldo_r9", "henry_thierry"}

    liam = evals["Liam Carter"]
    assert liam.best.legend_id == "xavi_hernandez"
    assert liam.best.pool_size == 1  # only one MC legend -> thin pool
    assert liam.thin_pool is True

    keeper = evals["Keeper Kid"]
    assert keeper.best.legend_id == "buffon_gigi"


def test_evaluate_age_filter_and_unmapped(config, sample):
    players, legends = sample
    evals = {e.player.name: e for e in evaluate_all(players, legends, config)}
    assert evals["Old Veteran"].age_eligible is False
    assert evals["Old Veteran"].best is None
    assert evals["Mystery Kid"].note == "position unmapped"
    assert evals["Mystery Kid"].best is None


def test_squad_percentile_assigned(config, sample):
    players, legends = sample
    evals = [e for e in evaluate_all(players, legends, config) if e.best]
    assert all(e.squad_percentile is not None for e in evals)
    # the strongest comp should be at the top of the squad distribution
    top = max(evals, key=lambda e: e.best.similarity)
    assert top.squad_percentile == 100.0


def test_known_fixtures_obvious_match(config, fixtures_dir):
    players = load_players(fixtures_dir / "players.known.csv", config).players
    legends = load_legends(fixtures_dir / "legends.known.json", config).legends
    evals = {e.player.name: e for e in evaluate_all(players, legends, config)}
    assert evals["Clear Defender"].best.legend_id == "defender_ideal"
    assert evals["Clear Striker"].best.legend_id == "striker_ideal"
