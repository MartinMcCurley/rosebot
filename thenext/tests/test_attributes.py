"""Tests for the canonical namespace and FM position-string parsing."""

from __future__ import annotations

import json

import pytest

from next_mod.attributes import AttributeNamespace, PositionMap
from next_mod.errors import AttributeNameError, ConfigError


@pytest.fixture(scope="module")
def namespace(config_dir):
    return AttributeNamespace.load(config_dir / "attributes.json")


@pytest.fixture(scope="module")
def posmap(config_dir):
    return PositionMap.load(config_dir / "position_map.json")


# -- namespace ---------------------------------------------------------------

def test_namespace_counts(namespace):
    assert len(namespace.technical) == 14
    assert len(namespace.mental) == 14
    assert len(namespace.physical) == 8
    assert len(namespace.goalkeeping) == 11


def test_outfield_excludes_goalkeeping(namespace):
    assert "Tackling" in namespace.outfield
    assert "Reflexes" not in namespace.outfield
    # outfield = technical + mental + physical = 14 + 14 + 8
    assert len(namespace.outfield) == 36


def test_goalkeeper_swaps_technical_for_goalkeeping(namespace):
    gk = namespace.goalkeeper
    assert "Reflexes" in gk
    assert "Tackling" not in gk  # technical dropped
    assert "Composure" in gk     # mental retained
    assert "Pace" in gk          # physical retained
    assert len(gk) == 11 + 14 + 8


def test_attributes_for_group_gk_vs_outfield(namespace):
    assert namespace.attributes_for_group("GK") == namespace.goalkeeper
    assert namespace.attributes_for_group("DC") == namespace.outfield


def test_require_known_accepts_canonical(namespace):
    namespace.require_known("Off the Ball")  # no raise


def test_require_known_rejects_unknown_with_clear_message(namespace):
    with pytest.raises(AttributeNameError) as exc:
        namespace.require_known("Offtheball", context="legend 'x'")
    msg = str(exc.value)
    assert "Offtheball" in msg
    assert "legend 'x'" in msg
    assert "config/attributes.json" in msg


def test_duplicate_attribute_rejected(tmp_path):
    bad = tmp_path / "attributes.json"
    bad.write_text(json.dumps({
        "technical": ["Tackling", "Tackling"],
        "mental": [], "physical": [], "goalkeeping": [],
    }))
    with pytest.raises(ConfigError, match="duplicate"):
        AttributeNamespace.load(bad)


def test_missing_category_rejected(tmp_path):
    bad = tmp_path / "attributes.json"
    bad.write_text(json.dumps({"technical": [], "mental": [], "physical": []}))
    with pytest.raises(ConfigError, match="goalkeeping"):
        AttributeNamespace.load(bad)


def test_missing_file_rejected(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        AttributeNamespace.load(tmp_path / "nope.json")


# -- position parsing --------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("GK", ["GK"]),
    ("D (C)", ["DC"]),
    ("D (R)", ["DLR"]),
    ("D (L)", ["DLR"]),
    ("WB (R)", ["DLR"]),
    ("DM", ["DM"]),
    ("M (C)", ["MC"]),
    ("AM (C)", ["AMC"]),
    ("AM (R)", ["AMLR"]),
    ("ST (C)", ["ST"]),
    ("F (C)", ["ST"]),
])
def test_explicit_simple_positions(posmap, raw, expected):
    assert posmap.resolve(raw) == expected


def test_mrc_does_not_map_to_fullback(posmap):
    # Regression: the original spec bug mapped M (RC) -> ["MC","DLR"].
    assert posmap.resolve("M (RC)") == ["MC"]
    assert "DLR" not in posmap.resolve("M (RC)")


def test_compound_multigroup(posmap):
    assert posmap.resolve("M/AM (C)") == ["MC", "AMC"]


def test_d_rlc_splits_central_and_wide(posmap):
    groups = posmap.resolve("D (RLC)")
    assert set(groups) == {"DC", "DLR"}


def test_whitespace_and_case_insensitive(posmap):
    assert posmap.resolve("  d   (c) ") == ["DC"]


def test_unmapped_returns_empty(posmap):
    assert posmap.resolve("Sweeper Keeper Deluxe!!") == []
    assert posmap.resolve("") == []


def test_fallback_parses_unlisted_string(posmap):
    # A string not in the explicit map, exercised via per-role fallback.
    # 'AM (RLC)' is not an explicit key -> C=AMC, R/L=AMLR.
    assert set(posmap.resolve("AM (RLC)")) == {"AMC", "AMLR"}


@pytest.mark.parametrize("raw,expected", [
    ("D", ["DC"]),          # bare role, no sides -> central default
    ("M", ["MC"]),
    ("AM", ["AMC"]),
    ("F", ["ST"]),
    ("WB (C)", ["DLR"]),    # WB is always full-back/wing-back
    ("DM (C)", ["DM"]),
    ("ST (R)", ["ST"]),
    ("GK (C)", ["GK"]),
    ("SW (C)", []),         # unknown role -> unmapped
])
def test_per_role_fallback(posmap, raw, expected):
    assert posmap.resolve(raw) == expected


def test_position_map_rejects_unknown_group(tmp_path):
    bad = tmp_path / "position_map.json"
    bad.write_text(json.dumps({"groups": ["DC"], "map": {"D (C)": ["WINGBACK"]}}))
    with pytest.raises(ConfigError, match="unknown group"):
        PositionMap.load(bad)
