"""Tests for the weights / column-map / scoring config loaders."""

from __future__ import annotations

import json

import pytest

from next_mod.attributes import AttributeNamespace
from next_mod.config import (
    ColumnMap,
    Config,
    ScoringConfig,
    WeightProfiles,
)
from next_mod.errors import AttributeNameError, ConfigError


@pytest.fixture(scope="module")
def namespace(config_dir):
    return AttributeNamespace.load(config_dir / "attributes.json")


# -- weights -----------------------------------------------------------------

def test_weights_load_and_defaults(config_dir, namespace):
    w = WeightProfiles.load(config_dir / "weights.json", namespace)
    # listed attribute uses its profile weight
    assert w.weight_for("DC", "Marking") == 2.0
    # unlisted attribute falls back to default_base
    assert w.weight_for("DC", "Finishing") == w.default_base
    # underscore markers (_derived) are stripped, not treated as attributes
    assert "_derived" not in w.profiles["DM"]


def test_weights_vector_covers_attribute_set(config_dir, namespace):
    w = WeightProfiles.load(config_dir / "weights.json", namespace)
    attrs = namespace.attributes_for_group("DC")
    vec = w.vector("DC", attrs)
    assert set(vec) == set(attrs)
    assert all(v > 0 for v in vec.values())


def test_weights_reject_unknown_attribute(tmp_path, namespace):
    bad = tmp_path / "weights.json"
    bad.write_text(json.dumps({
        "default_base": 0.2,
        "profiles": {"DC": {"Tackel": 2.0}},
    }))
    with pytest.raises(AttributeNameError, match="Unknown attribute 'Tackel'"):
        WeightProfiles.load(bad, namespace)


def test_weights_reject_nonpositive_base(tmp_path, namespace):
    bad = tmp_path / "weights.json"
    bad.write_text(json.dumps({"default_base": 0, "profiles": {}}))
    with pytest.raises(ConfigError, match="default_base"):
        WeightProfiles.load(bad, namespace)


# -- column map --------------------------------------------------------------

def test_column_map_loads(config_dir):
    cm = ColumnMap.load(config_dir / "column_map.json")
    assert cm.attributes["Tck"] == "Tackling"
    assert cm.meta["Name"] == "Name"


def test_column_map_requires_attributes(tmp_path):
    bad = tmp_path / "column_map.json"
    bad.write_text(json.dumps({"meta": {"Name": "Name"}, "attributes": {}}))
    with pytest.raises(ConfigError, match="no 'attributes' mapping"):
        ColumnMap.load(bad)


# -- scoring -----------------------------------------------------------------

def test_scoring_defaults_match_roadmap(config_dir):
    s = ScoringConfig.load(config_dir / "scoring.json")
    assert s.metric == "weighted_euclidean"
    assert s.calibration == "full_range"
    assert s.max_age == 20
    assert s.min_age == 15
    assert s.min_similarity == 0.80
    assert s.min_known_weight_pct == 0.70
    assert s.effective_range.per_attribute is True
    assert s.cross_position.enabled is False


def test_scoring_partial_file_uses_defaults(tmp_path):
    p = tmp_path / "scoring.json"
    p.write_text(json.dumps({"metric": "weighted_cosine"}))
    s = ScoringConfig.load(p)
    assert s.metric == "weighted_cosine"
    assert s.max_age == 20  # default preserved


def test_scoring_rejects_bad_metric(tmp_path):
    p = tmp_path / "scoring.json"
    p.write_text(json.dumps({"metric": "manhattan"}))
    with pytest.raises(ConfigError, match="metric"):
        ScoringConfig.load(p)


def test_scoring_rejects_bad_calibration(tmp_path):
    p = tmp_path / "scoring.json"
    p.write_text(json.dumps({"calibration": "magic"}))
    with pytest.raises(ConfigError, match="calibration"):
        ScoringConfig.load(p)


def test_scoring_rejects_bad_min_similarity(tmp_path):
    p = tmp_path / "scoring.json"
    p.write_text(json.dumps({"min_similarity": 1.5}))
    with pytest.raises(ConfigError, match="min_similarity"):
        ScoringConfig.load(p)


def test_scoring_rejects_bad_known_weight_pct(tmp_path):
    p = tmp_path / "scoring.json"
    p.write_text(json.dumps({"min_known_weight_pct": 0}))
    with pytest.raises(ConfigError, match="min_known_weight_pct"):
        ScoringConfig.load(p)


def test_scoring_rejects_age_inversion(tmp_path):
    p = tmp_path / "scoring.json"
    p.write_text(json.dumps({"min_age": 25, "max_age": 20}))
    with pytest.raises(ConfigError, match="min_age"):
        ScoringConfig.load(p)


# -- aggregate ---------------------------------------------------------------

def test_config_from_dir(config_dir):
    cfg = Config.from_dir(config_dir)
    assert cfg.namespace.is_known("Pace")
    assert cfg.weights.weight_for("ST", "Finishing") == 2.0
    assert cfg.scoring.metric == "weighted_euclidean"
    assert cfg.position_map.resolve("D (C)") == ["DC"]


def test_config_from_missing_dir(tmp_path):
    with pytest.raises(ConfigError, match="Config directory not found"):
        Config.from_dir(tmp_path / "nope")
