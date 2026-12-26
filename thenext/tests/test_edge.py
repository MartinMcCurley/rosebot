"""M5 edge cases, calibration inspection, and coverage of the long-tail branches."""

from __future__ import annotations

import statistics

import pytest

from next_mod.config import Config, EffectiveRange, ScoringConfig
from next_mod.engine import (
    AttrStats,
    Calibrator,
    build_calibrator,
    evaluate_all,
    rank_pool,
    score_pair,
)
from next_mod.loaders import load_legends, load_players
from next_mod.models import Legend, Player


@pytest.fixture(scope="module")
def config(config_dir):
    return Config.from_dir(config_dir)


@pytest.fixture(scope="module")
def sample_legends(config, config_dir):
    return load_legends(config_dir.parent / "data" / "legends.sample.json", config).legends


def _full_outfield(config, base=10, **over) -> dict[str, float]:
    attrs = {a: float(base) for a in config.namespace.outfield}
    attrs.update({k: float(v) for k, v in over.items()})
    return attrs


# -- calibration branches ----------------------------------------------------

def test_effective_range_global_uses_global_stats():
    c = Calibrator("effective_range", per_attribute=False, fallback_min=1, fallback_max=20,
                   min_span=2, stats={}, global_stats=AttrStats(lo=8, hi=16, mean=12, std=2))
    assert c.normalize("AnyAttr", 12) == pytest.approx(0.5)
    assert c.normalize("AnyAttr", 8) == 0.0


def test_build_calibrator_global_when_not_per_attribute():
    scoring = ScoringConfig(calibration="effective_range", effective_range=EffectiveRange(per_attribute=False))
    players = [Player("P", 18, "D (C)", ["DC"], {"Marking": 12})]
    legends = [Legend("l", "L", "DC", 18, "", {"Marking": 16})]
    c = build_calibrator(scoring, players, legends)
    assert c.per_attribute is False
    assert c.global_stats.lo == 12 and c.global_stats.hi == 16


def test_cosine_zero_vectors_score_zero():
    # full_range normalises 0 -> 0, so both vectors are the zero vector.
    w = {"Corners": 1.0}
    cal = Calibrator("full_range", True, 1, 20, 2, {}, AttrStats(1, 20, 10, 0))
    sim, _, _, _ = score_pair({"Corners": 0}, {"Corners": 0}, w, cal,
                              metric="weighted_cosine", min_known_weight_pct=0.0)
    assert sim == 0.0


# -- ranking / pool edge cases ----------------------------------------------

def test_ties_get_distinct_ranks():
    player = Player("P", 18, "D (C)", ["DC"], {"Tackling": 15, "Marking": 15})
    w = {"Tackling": 1.0, "Marking": 1.0}
    pool = [
        Legend("a", "A", "DC", 18, "", {"Tackling": 15, "Marking": 15}),
        Legend("b", "B", "DC", 18, "", {"Tackling": 15, "Marking": 15}),
    ]
    cal = Calibrator("full_range", True, 1, 20, 2, {}, AttrStats(1, 20, 10, 0))
    results = rank_pool(player, pool, "DC", w, cal, ScoringConfig(min_known_weight_pct=1e-9))
    assert [r.rank for r in results] == [1, 2]
    assert results[0].similarity == pytest.approx(results[1].similarity)
    assert results[0].pool_size == 2


def test_empty_pool_returns_empty():
    player = Player("P", 18, "D (C)", ["DC"], {"Tackling": 15})
    cal = Calibrator("full_range", True, 1, 20, 2, {}, AttrStats(1, 20, 10, 0))
    assert rank_pool(player, [], "DC", {"Tackling": 1.0}, cal, ScoringConfig()) == []


# -- whole-player notes ------------------------------------------------------

def test_no_legends_in_position_group(config, sample_legends):
    # DM has no legend in the sample set.
    player = Player("Holding Mid", 18, "DM", ["DM"], _full_outfield(config, Tackling=16))
    evals = {e.player.name: e for e in evaluate_all([player], sample_legends, config)}
    assert evals["Holding Mid"].best is None
    assert evals["Holding Mid"].note == "no legends in position group"


def test_insufficient_data_note(config, sample_legends):
    # A DC player with only one known attribute is below the 70% known-weight floor.
    player = Player("Sparse CB", 18, "D (C)", ["DC"], {"Marking": 15})
    evals = {e.player.name: e for e in evaluate_all([player], sample_legends, config)}
    assert evals["Sparse CB"].best is None
    assert evals["Sparse CB"].note == "insufficient data"


def test_single_scored_player_has_no_squad_percentile(config, sample_legends):
    only = Player("Solo", 18, "D (C)", ["DC"], _full_outfield(config, Marking=16, Tackling=15))
    evals = evaluate_all([only], sample_legends, config)
    assert evals[0].best is not None
    assert evals[0].squad_percentile is None


def test_age_gap_none_when_player_age_missing(config, sample_legends):
    player = Player("No Age", None, "D (C)", ["DC"], _full_outfield(config, Marking=16, Tackling=15))
    ev = evaluate_all([player], sample_legends, config)[0]
    assert ev.best is not None
    assert ev.best.age_gap is None


def test_no_strong_comparison_when_below_threshold(config, sample_legends):
    # A flat, mediocre profile should not strongly resemble any sharp legend.
    player = Player("Average Joe", 18, "D (C)", ["DC"], _full_outfield(config, base=10))
    strict = ScoringConfig(min_similarity=0.99)
    import dataclasses
    cfg = dataclasses.replace(config, scoring=strict)
    ev = evaluate_all([player], sample_legends, cfg)[0]
    assert ev.best is not None
    assert ev.strong_match is False
    assert ev.note == "no strong comparison"


# -- calibration inspection (the M5 'look at the distribution' step) ---------

def test_effective_range_spreads_distribution_more_than_full_range(config, config_dir):
    """effective_range should separate matches more than full_range (less compression).

    This is the empirical check behind ROADMAP 4.5: with full_range almost everyone
    clusters near 1.0; observed per-attribute scaling pulls the field apart so the
    min_similarity gate can actually discriminate.
    """
    import dataclasses

    data = config_dir.parent / "data"
    players = load_players(data / "players.sample.csv", config).players
    legends = load_legends(data / "legends.sample.json", config).legends

    def best_sims(calibration: str) -> list[float]:
        cfg = dataclasses.replace(
            config, scoring=dataclasses.replace(config.scoring, calibration=calibration)
        )
        return [e.best.similarity for e in evaluate_all(players, legends, cfg) if e.best]

    full = best_sims("full_range")
    eff = best_sims("effective_range")
    # full_range compresses high (mean closer to 1); effective_range sits lower.
    assert statistics.mean(eff) < statistics.mean(full)
    # and effective_range keeps the field below the naive 0.80 gate less universally
    assert min(eff) < min(full)
