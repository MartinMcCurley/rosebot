"""The same attribute profile earns a prospect label only with age and PA evidence."""

import csv
import json

import pytest

from next_mod.cli import main


@pytest.mark.parametrize("override,eligible", [([], True), (["--min-pa", "146"], False)])
def test_shortlist_label_requires_age_and_pa(config_dir, tmp_path, capsys, override, eligible):
    legend = json.loads((config_dir.parent / "data/legends.sample.json").read_text())[0]
    legend.update(id="boundary", name="Boundary reference", tier="club_favourite",
                  reference_kind="historical", era="test", source="test archive")
    rival = dict(legend, id="other", name="Other reference",
                 attributes={key: 2 for key in legend["attributes"]})
    rows = [
        ("Boundary", 20, 145),
        ("Low PA", 18, 144),
        ("Unknown PA", 18, None),
        ("Unknown age", None, 180),
        ("Too old", 21, 180),
    ]
    players = [
        {"key": f"{uid:024x}", "uid": uid, "name": name, "age": age, "pa": pa,
         "positions": {"DC": 20}, "attributes": legend["attributes"]}
        for uid, (name, age, pa) in enumerate(rows, 1)
    ]
    source = tmp_path / "shortlist.json"
    source.write_text(json.dumps({"format": "rosebot-shortlist", "version": 1, "players": players}))
    references = tmp_path / "legends.json"
    references.write_text(json.dumps([legend, rival]))
    output = tmp_path / "matches.csv"
    assert main(["run", "--players", str(source), "--legends", str(references),
                 "--out-csv", str(output), *override]) == 0
    console = capsys.readouterr().out
    assert console.count("The Next " + legend["name"]) == int(eligible)
    with output.open(encoding="utf-8", newline="") as stream:
        reports = {row["Player"]: row for row in csv.DictReader(stream)}
    assert reports["Boundary"]["Status"] == ("match" if eligible else "filtered: PA below minimum")
    assert reports["Boundary"]["PA"] == "145"
    assert reports["Low PA"]["Status"] == "filtered: PA below minimum"
    assert reports["Unknown PA"]["Status"] == "potential ability unknown"
    assert reports["Unknown age"]["Status"] == "age unknown"
    assert reports["Too old"]["Status"] == "filtered: age"
    assert all(not reports[name]["BestLegend"] for name, _, _ in rows[1:])


def test_requested_pa_floor_on_legacy_export(config_dir, capsys):
    data = config_dir.parent / "data"
    args = ["run", "--players", str(data / "players.sample.csv"),
            "--legends", str(data / "legends.sample.json")]
    assert main(args) == 0
    assert "(similarity only)" in capsys.readouterr().out
    assert main([*args, "--min-pa", "145"]) == 0
    assert "0/6 players with a strong match" in capsys.readouterr().out
    assert main([*args, "--min-pa", "201"]) == 2
    assert "min_pa" in capsys.readouterr().err
