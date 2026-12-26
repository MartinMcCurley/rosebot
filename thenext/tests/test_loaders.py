"""Tests for player (CSV/HTML) and legends (JSON/CSV) ingestion + validation."""

from __future__ import annotations

import json

import pytest

from next_mod.config import Config
from next_mod.errors import AttributeNameError, ColumnMappingError, ValidationError
from next_mod.loaders import coerce_attribute, load_legends, load_players


@pytest.fixture(scope="module")
def config(config_dir):
    return Config.from_dir(config_dir)


DATA = None  # resolved via repo root in conftest's REPO_ROOT


@pytest.fixture(scope="module")
def data_dir(config_dir):
    return config_dir.parent / "data"


# -- cell coercion -----------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("14", 14.0),
    ("  9 ", 9.0),
    ("12-16", 14.0),
    ("12–16", 14.0),       # en dash
    ("15-18", 16.5),
    ("", None),
    ("-", None),
    ("N/A", None),
    ("*", None),
    ("★★★", None),
    ("abc", None),
    (None, None),
])
def test_coerce_attribute_midpoint(raw, expected):
    assert coerce_attribute(raw) == expected


def test_coerce_range_as_missing_mode():
    assert coerce_attribute("12-16", range_mode="missing") is None


# -- players: CSV ------------------------------------------------------------

def test_load_players_csv_sample(config, data_dir):
    res = load_players(data_dir / "players.sample.csv", config)
    names = {p.name for p in res.players}
    assert {"Marco Bianchi", "Junior Santos", "Liam Carter", "Old Veteran"} <= names
    by_name = {p.name: p for p in res.players}
    assert by_name["Marco Bianchi"].groups == ["DC"]
    assert by_name["Marco Bianchi"].age == 18
    assert by_name["Liam Carter"].groups == ["MC"]
    assert by_name["Keeper Kid"].groups == ["GK"]


def test_load_players_csv_coerces_dirty_cells(config, data_dir):
    res = load_players(data_dir / "players.sample.csv", config)
    junior = next(p for p in res.players if p.name == "Junior Santos")
    assert junior.attributes["Finishing"] == 16.5      # "15-18" -> midpoint
    assert junior.attributes["Corners"] is None         # blank -> missing


def test_load_players_unmapped_position_warns(config, data_dir):
    res = load_players(data_dir / "players.sample.csv", config)
    mystery = next(p for p in res.players if p.name == "Mystery Kid")
    assert mystery.groups == []
    assert any("Mystery Kid" in w and "unmapped" in w for w in res.warnings)


def test_load_players_range_as_missing(config, data_dir):
    res = load_players(data_dir / "players.sample.csv", config, range_mode="missing")
    junior = next(p for p in res.players if p.name == "Junior Santos")
    assert junior.attributes["Finishing"] is None


# -- players: HTML (full-name identity mapping) ------------------------------

def test_load_players_html_identity_headers(config, data_dir):
    res = load_players(data_dir / "players.sample.html", config)
    by_name = {p.name: p for p in res.players}
    assert "Marco Bianchi" in by_name
    # HTML uses full attribute names -> resolved by identity, not the short-code map
    assert by_name["Marco Bianchi"].attributes["Tackling"] is not None
    assert by_name["Marco Bianchi"].groups == ["DC"]


# -- players: error cases ----------------------------------------------------

def test_missing_name_column_errors(config, tmp_path):
    bad = tmp_path / "p.csv"
    bad.write_text("Foo,Bar\n1,2\n")
    with pytest.raises(ColumnMappingError, match="Name"):
        load_players(bad, config)


def test_no_attribute_columns_errors(config, tmp_path):
    bad = tmp_path / "p.csv"
    bad.write_text("Name,Age,Position\nJoe,18,D (C)\n")
    with pytest.raises(ColumnMappingError, match="attribute columns"):
        load_players(bad, config)


def test_unsupported_player_extension(config, tmp_path):
    bad = tmp_path / "p.txt"
    bad.write_text("nope")
    with pytest.raises(ValidationError, match="Unsupported"):
        load_players(bad, config)


# -- legends: JSON -----------------------------------------------------------

def test_load_legends_sample(config, data_dir):
    res = load_legends(data_dir / "legends.sample.json", config)
    ids = {l.id for l in res.legends}
    assert {"maldini_paolo", "ronaldo_r9", "buffon_gigi"} <= ids
    maldini = next(l for l in res.legends if l.id == "maldini_paolo")
    assert maldini.position_group == "DC"
    assert maldini.attributes["Marking"] == 16


def test_legend_unknown_group_errors(config, tmp_path):
    bad = tmp_path / "l.json"
    bad.write_text(json.dumps([{
        "id": "x", "name": "X", "position_group": "SWEEPER",
        "snapshot_age": 18, "attributes": {"Tackling": 15},
    }]))
    with pytest.raises(ValidationError, match="unknown position_group"):
        load_legends(bad, config)


def test_legend_unknown_attribute_errors(config, tmp_path):
    bad = tmp_path / "l.json"
    bad.write_text(json.dumps([{
        "id": "x", "name": "X", "position_group": "DC",
        "snapshot_age": 18, "attributes": {"Tackel": 15},
    }]))
    with pytest.raises(AttributeNameError, match="Tackel"):
        load_legends(bad, config)


def test_legend_out_of_range_value_errors(config, tmp_path):
    bad = tmp_path / "l.json"
    bad.write_text(json.dumps([{
        "id": "x", "name": "X", "position_group": "DC",
        "snapshot_age": 18, "attributes": {"Tackling": 25},
    }]))
    with pytest.raises(ValidationError, match="out of range"):
        load_legends(bad, config)


def test_legend_snapshot_age_warning(config, tmp_path):
    f = tmp_path / "l.json"
    f.write_text(json.dumps([{
        "id": "x", "name": "X", "position_group": "DC",
        "snapshot_age": 30, "attributes": {"Tackling": 15, "Marking": 15},
    }]))
    res = load_legends(f, config)
    assert any("snapshot_age" in w for w in res.warnings)


def test_duplicate_legend_id_errors(config, tmp_path):
    bad = tmp_path / "l.json"
    bad.write_text(json.dumps([
        {"id": "x", "name": "A", "position_group": "DC", "snapshot_age": 18,
         "attributes": {"Tackling": 15}},
        {"id": "x", "name": "B", "position_group": "DC", "snapshot_age": 18,
         "attributes": {"Tackling": 15}},
    ]))
    with pytest.raises(ValidationError, match="Duplicate legend id"):
        load_legends(bad, config)


# -- legends: CSV ------------------------------------------------------------

def test_load_legends_csv(config, tmp_path):
    f = tmp_path / "l.csv"
    f.write_text(
        "id,name,position_group,snapshot_age,era,Tackling,Marking,Pace\n"
        "a,Player A,DC,18,fixture,15,16,14\n"
    )
    res = load_legends(f, config)
    assert len(res.legends) == 1
    assert res.legends[0].attributes["Marking"] == 16
