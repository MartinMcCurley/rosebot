"""Release rules for awarding a dated legend comparison."""
from dataclasses import replace

import csv
import json

import pytest

from next_mod.cli import main
from next_mod.config import Config
from next_mod.engine import evaluate_all
from next_mod.errors import ConfigError, ValidationError
from next_mod.loaders import legends_from_records, load_legends
from next_mod.models import Legend, Player
from next_mod.report import biggest_difference, format_console


@pytest.fixture(scope="module")
def config(config_dir):
    return Config.from_dir(config_dir)


def reference(config, name, value, **overrides):
    base = Legend(name, name, "ST", 18, attributes=dict.fromkeys(config.namespace.outfield, value),
                  source="Fixture archive", reference_kind="historical")
    return replace(base, **overrides)


def prospect(reference, pa=180, **overrides):
    base = Player("Prospect", 18, "ST", ["ST"], reference.attributes, potential_ability=pa,
                  key="0" * 24)
    return replace(base, **overrides)


def test_potential_blocks_closest_style_without_awarding_runner_up(config):
    r9 = reference(config, "R9", 17, tier="all_time")
    other = reference(config, "Other", 15)
    for pa in (179, 180):
        ev, = evaluate_all([prospect(r9, pa)], [other, r9], config)
        assert ev.best.legend_id == "R9" and ev.best.min_pa == 180
        assert ev.runner_up.legend_id == "Other"
        assert ev.best.similarity == 1 and ev.margin == pytest.approx(.1)
        assert ev.strong_match == (pa == 180)
        assert ev.credible_pool_size == 2
        assert ev.note == ("" if pa == 180 else "below legend PA floor (180)")


def test_override_and_global_floor(config):
    special = reference(config, "Special", 16, tier="world_class", min_pa=168)
    other = reference(config, "Other", 13)
    player = prospect(special, 168)
    ev, = evaluate_all([player], [special, other], config)
    assert ev.strong_match and ev.best.min_pa == 168
    stricter = replace(config, scoring=replace(config.scoring, min_pa=175))
    ev, = evaluate_all([player], [special, other], stricter)
    assert not ev.strong_match and ev.best is None


def test_sole_sparse_tied_or_cross_position_near_tie(config):
    centre = reference(config, "Centre", 16)
    player = prospect(centre, groups=["ST", "AMLR"])
    other = reference(config, "Other", 12)
    sparse = reference(config, "Sparse", 12, attributes={"Pace": 12})
    for refs in ([centre], [centre, sparse]):
        ev, = evaluate_all([player], refs, config)
        assert ev.note == "too few comparable references"
        assert ev.credible_pool_size == 1 and ev.runner_up is None
    for gap, group in [(0, "ST"), (.1, "ST"), (.1, "AMLR")]:
        narrow = reference(config, "Narrow", 16 - gap, position_group=group)
        ev, = evaluate_all([player], [centre, other, narrow], config)
        assert ev.note == "no clear winner"
        assert not ev.strong_match and ev.margin < .02
    exact_margin = reference(config, "Boundary", 15.6)
    ev, = evaluate_all([player], [centre, exact_margin], config)
    assert ev.strong_match and ev.margin == pytest.approx(.02)


def test_only_sourced_youth_profiles_can_support_labels(config):
    strongest = reference(config, "Real", 16)
    other = reference(config, "Other", 12)
    player = prospect(strongest)
    for insufficient in [dict(source=""), dict(snapshot_age=27), dict(reference_kind="illustrative")]:
        unqualified = reference(config, "Diagnostic", 16, **insufficient)
        ev, = evaluate_all([player], [strongest, unqualified], config)
        assert ev.note == "too few comparable references" and ev.credible_pool_size == 1
        ev, = evaluate_all([player], [unqualified], config)
        assert ev.note == "requires a sourced youth reference"
        ev, = evaluate_all([player], [strongest, other, unqualified], config)
        assert ev.strong_match and ev.runner_up.legend_name == "Other"


def test_career_reference_cannot_compare_against_own_snapshot(config):
    career = reference(config, "Captain", 17, reference_kind="career", player_key="0" * 24)
    other = reference(config, "Rival", 13)
    future_youth = prospect(career, key="1" * 24)
    ev, = evaluate_all([future_youth], [career, other], config)
    assert ev.strong_match and ev.best.legend_name == "Captain"
    self, = evaluate_all([prospect(career)], [career, other], config)
    assert not self.strong_match and self.best.legend_name != "Captain"
    unidentified, = evaluate_all([prospect(career, key="")], [career, other], config)
    assert not unidentified.strong_match


def test_diff_and_low_absolute_score(config):
    main = reference(config, "Main", 18)
    other = reference(config, "Other", 2)
    attrs = main.attributes | {"Finishing": 12}
    ev, = evaluate_all([prospect(main, attributes=attrs)], [main, other], config)
    assert biggest_difference(ev.best) == "Finishing 12 vs 18"
    assert "biggest weighted difference" in format_console([ev], config)
    ev, = evaluate_all([prospect(main, attributes=dict.fromkeys(attrs, 12))], [main, other], config)
    assert not ev.strong_match and ev.note == "no strong comparison"


def test_csv_legend_metadata(config, tmp_path):
    path = tmp_path / "legends.csv"
    path.write_text("id,name,position_group,snapshot_age,tier,min_pa,reference_kind,source,Finishing\n"
                    "a,A,ST,18,world_class,172,historical,Recorded database,16\n"
                    "b,B,ST,18,,,,,15\n")
    a, b = load_legends(path, config).legends
    assert a.sourced_youth and a.min_pa == 172 and a.tier == "world_class"
    assert not b.sourced_youth and b.tier == "club_favourite"


@pytest.mark.parametrize("field,value", [("tier", "none"), ("min_pa", 201), ("min_pa", True),
                                         ("reference_kind", "invented"), ("source", {}),
                                         ("reference_kind", "career")])
def test_invalid_metadata(config, field, value):
    rec = dict(id="a", name="A", position_group="ST", age=18, attributes={"Pace": 12})
    with pytest.raises(ValidationError):
        legends_from_records([rec | {field: value}], config)


@pytest.mark.parametrize("settings", [{"tier_floors": {"club_favourite": False}},
                                      {"tier_floors": {}}, {"min_pool_for_confident": 1},
                                      {"min_winner_margin": 0}, {"max_labels_per_legend": 0}])
def test_invalid_policy(config, settings):
    with pytest.raises(ConfigError):
        replace(config.scoring, **settings).validate()


def test_cap_by_legend_and_capture_uses_strongest_then_margin_then_key(config):
    high = reference(config, "High", 16)
    low = reference(config, "Low", 10)
    players = [
        prospect(high, key=f"{i:024x}", name=f"P{i}",
                 attributes=dict.fromkeys(high.attributes, value))
        for i, value in enumerate([15, 15, 17, 15, 16, 10, 10, 10, 10], 1)
    ]
    def evaluate(cohort):
        return {ev.player.name: ev for ev in evaluate_all(cohort, [high, low], config)}

    first = evaluate(players)
    # P5 is the closest. P3 is equidistant with P1/2/4 but beats its rival more clearly.
    expected = {"P5", "P3", "P1", "P6", "P7", "P8"}
    assert {name for name, ev in first.items() if ev.strong_match} == expected
    assert {name for name, ev in evaluate(players[::-1]).items() if ev.strong_match} == expected
    assert first["P2"].best.legend_name == "High"
    assert first["P2"].note == "legend headline limit (3)"
    assert first["P9"].note == "legend headline limit (3)"
    assert evaluate(players[8:])["P9"].strong_match  # a fresh dated cohort


def test_multipart_cli_shares_configurable_cap(config, config_dir, tmp_path):
    winner, rival = [reference(config, name, v) for name, v in [("Winner", 16), ("Rival", 10)]]
    refs = tmp_path / "refs.json"
    refs.write_text(json.dumps([{"id": r.id, "name": r.name, "position_group": "ST",
                                 "snapshot_age": 18, "source": r.source, "attributes": r.attributes}
                                for r in (winner, rival)]))
    inputs = []
    for index, uids in enumerate([[3, 4], [1, 2]]):
        f = tmp_path / f"part{index}.json"
        players = [{"key": f"{uid:024x}", "uid": uid, "age": 17, "pa": 185,
                    "name": str(uid), "positions": {"ST": 20}, "attributes": winner.attributes}
                   for uid in uids]
        f.write_text(json.dumps({"format": "rosebot-shortlist", "version": 1,
                                 "scope": "Rangers", "game_date": "2027-03-24", "players": players}))
        inputs.append(str(f))
    out = tmp_path / "out.csv"
    assert main(["run", "--players", *inputs, "--legends", str(refs), "--config-dir", str(config_dir),
                 "--max-labels-per-legend", "2", "--out-csv", str(out)]) == 0
    with out.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert {r["Player"] for r in rows if r["Label"]} == {"1", "2"}
    assert {r["Status"] for r in rows if not r["Label"]} == {"legend headline limit (2)"}
