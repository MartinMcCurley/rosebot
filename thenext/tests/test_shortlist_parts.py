"""Replaying a split FM27 shortlist must give the same scores as one cohort."""
import csv
import json

import pytest

from next_mod.cli import main


def document(key, value, day="2027-03-24", scope="Rangers"):
    return {
        "format": "rosebot-shortlist", "version": 1, "scope": scope,
        "players": [{"key": f"{key:024x}", "uid": key, "name": f"Player {key}", "captured": day,
                     "age": 17, "pa": 170, "positions": {"ST": 20},
                     "attributes": {"Finishing": value}}],
    }


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")
    return str(path)


def test_parts_score_identically_to_single_cohort(config_dir, tmp_path):
    legends = json.loads((config_dir.parent / "data/legends.sample.json").read_text())
    striker = next(legend for legend in legends if legend["position_group"] == "ST")
    references = write(tmp_path / "legends.json", [striker])
    one, two = document(1, 12), document(2, 2)
    for snapshot in (one, two):
        row = snapshot["players"][0]
        row["attributes"] = {**striker["attributes"], **row["attributes"]}
    # One part provides the date on its rows, the other at the envelope level.
    two["game_date"] = two["players"][0].pop("captured")
    inputs = [write(tmp_path / "alpha.json", one), write(tmp_path / "beta.json", two)]
    combined = write(tmp_path / "whole.json", {**one, "players": one["players"] + two["players"]})

    def scores(paths, *options):
        report = tmp_path / "report.csv"
        assert main(["run", "--players", *paths, "--legends", references,
                     "--out-csv", str(report), *options]) == 0
        with report.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    rows = scores(inputs)
    assert len(rows) == 2
    assert rows == scores([combined])
    assert rows[0]["Similarity%"] == scores(inputs[:1])[0]["Similarity%"]
    assert scores(inputs, "--calibration", "effective_range")[0]["Similarity%"] != (
        scores(inputs[:1], "--calibration", "effective_range")[0]["Similarity%"])


@pytest.mark.parametrize("change,error", [
    ("scope", "same career scope"), ("empty scope", "nonempty career scope"),
    ("date", "same career scope"), ("within part", "one in-game capture date"),
    ("duplicate", "duplicate player key"), ("no date", "capture date"),
    ("malformed date", "YYYY-MM-DD"), ("mixed format", "all be Rosebot shortlist JSON"),
])
def test_cli_rejects_unrelated_parts(tmp_path, config_dir, capsys, change, error):
    one, two = document(1, 12), document(2, 13)
    row = two["players"][0]
    if change in {"scope", "empty scope"}:
        two["scope"] = "Billericay" if change == "scope" else " "
    elif change == "date":
        row["captured"] = "2027-06-01"
    elif change == "within part":
        two["game_date"] = "2027-06-01"
    elif change == "no date":
        row.pop("captured")
        two["exported"] = "2027-03-24T12:00:00Z"
    elif change == "malformed date":
        row["captured"] = "2027-02-30"
    elif change == "duplicate":
        row["key"] = one["players"][0]["key"]
    first = write(tmp_path / "part1.json", one)
    second = write(tmp_path / ("part2.csv" if change == "mixed format" else "part2.json"), two)
    assert main(["run", "--players", first, second, "--legends",
                 str(config_dir.parent / "data/legends.sample.json")]) == 2
    assert error in capsys.readouterr().err
