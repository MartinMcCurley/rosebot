"""Exercise the Rosebot shortlist contract through the public loader."""

import json

import pytest

from next_mod.config import Config
from next_mod.errors import ValidationError
from next_mod.loaders import load_players


@pytest.fixture(scope="module")
def config(config_dir):
    return Config.from_dir(config_dir)


@pytest.fixture
def snapshot():
    return {
        "format": "rosebot-shortlist", "version": 1,
        "players": [{
            "key": "0" * 24, "uid": 123, "name": "Forward", "age": 17, "pa": 165,
            "positions": {"MC": 14, "ST": 20, "AML": 15, "AMR": 17},
            "attributes": {"OffTheBall": 15, "FreeKicks": 7, "TendencyToPunch": 4,
                           "OneOnOnes": 8, "Dirtiness": 3, "Finishing": 0},
            "raw": {"OffTheBall": 74, "FirstTouch": 15},
        }],
    }


def read(snapshot, config, tmp_path):
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(snapshot), encoding="utf-8")
    return load_players(path, config).players


def test_established_positions_display_scale_and_unknown_attributes(snapshot, config, tmp_path):
    player, = read(snapshot, config, tmp_path)
    assert player.age == 17 and player.potential_ability == 165 and player.requires_potential
    assert player.groups == ["ST", "AMLR"]
    assert player.attributes == {
        "Off the Ball": 15, "Free Kick Taking": 7, "Punching": 4, "One on Ones": 8,
        "Finishing": None,
    }


@pytest.mark.parametrize("pa", [None, -9, 0, 65535])
def test_missing_observations_do_not_supply_evidence(snapshot, config, tmp_path, pa):
    record = snapshot["players"][0]
    record.update(age=None, pa=pa, positions={"ST": 14})
    del record["attributes"]
    player, = read(snapshot, config, tmp_path)
    assert player.requires_potential
    assert player.age is None and player.potential_ability is None
    assert not player.attributes and not player.groups


@pytest.mark.parametrize("overrides", [
    {"format": "other"}, {"version": True}, {"version": 2}, {"players": {}},
])
def test_invalid_envelope(snapshot, config, tmp_path, overrides):
    with pytest.raises(ValidationError):
        read(snapshot | overrides, config, tmp_path)


@pytest.mark.parametrize("overrides, error", [
    ({"key": "123"}, "player key"), ({"uid": -1}, "UID"),
    ({"pa": True}, "PA"), ({"age": 16.9}, "age"), ({"positions": []}, "positions"),
    ({"attributes": {"Finishing": 76}}, "Finishing"),
])
def test_invalid_player_fields(snapshot, config, tmp_path, overrides, error):
    snapshot["players"][0].update(overrides)
    with pytest.raises(ValidationError, match=error):
        read(snapshot, config, tmp_path)


def test_duplicate_keys(snapshot, config, tmp_path):
    snapshot["players"] *= 2
    with pytest.raises(ValidationError, match="duplicate"):
        read(snapshot, config, tmp_path)


@pytest.mark.parametrize("header", ["PA", "Potential Ability"])
def test_tabular_potential_is_explicit_and_requires_exact_value(config, tmp_path, header):
    path = tmp_path / "players.csv"
    path.write_text(
        f"Name,Age,Position,Fin,{header}\nFirst,17,ST,14,150\n"
        "Second,18,ST,16,140-170\nThird,17-19,ST,13,\n"
    )
    players = load_players(path, config).players
    assert all(player.requires_potential for player in players)
    assert [p.potential_ability for p in players] == [150, None, None]
    assert players[2].age is None
