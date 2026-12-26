"""Tests for console/CSV/HTML rendering and the CLI entry point."""

from __future__ import annotations

import csv

import pytest

from next_mod.cli import main
from next_mod.config import Config
from next_mod.engine import evaluate_all
from next_mod.loaders import load_legends, load_players
from next_mod import report


@pytest.fixture(scope="module")
def config(config_dir):
    return Config.from_dir(config_dir)


@pytest.fixture(scope="module")
def data_dir(config_dir):
    return config_dir.parent / "data"


@pytest.fixture(scope="module")
def evals(config, data_dir):
    players = load_players(data_dir / "players.sample.csv", config).players
    legends = load_legends(data_dir / "legends.sample.json", config).legends
    return evaluate_all(players, legends, config)


# -- console -----------------------------------------------------------------

def test_console_headlines(evals, config):
    text = report.format_console(evals, config)
    assert "Closest style: Paolo Maldini (similarity only)" in text
    assert "thin reference pool" in text          # MC/GK pools are tiny
    assert "filtered: age" in text                # Old Veteran
    assert "position unmapped" in text            # Mystery Kid
    assert text.isascii()                         # console output stays ASCII-safe


def test_top_drivers_sorted_by_support(evals):
    marco = next(e for e in evals if e.player.name == "Marco Bianchi")
    drivers = report.top_drivers(marco.best, n=3)
    supports = [c.support for c in drivers]
    assert supports == sorted(supports, reverse=True)


def test_alternatives_excludes_best(evals, config):
    marco = next(e for e in evals if e.player.name == "Marco Bianchi")
    alts = report.alternatives(marco, config.scoring.top_n)
    assert marco.best.legend_id not in {a.legend_id for a in alts}


# -- CSV ---------------------------------------------------------------------

def test_write_csv(evals, config, tmp_path):
    out = tmp_path / "r.csv"
    report.write_csv(evals, out, config)
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    by = {r["Player"]: r for r in rows}
    assert by["Marco Bianchi"]["BestLegend"] == "Paolo Maldini"
    assert by["Marco Bianchi"]["WinningGroup"] == "DC"
    assert by["Marco Bianchi"]["PoolSize"] == "2"
    assert by["Old Veteran"]["Status"] == "filtered: age"
    assert by["Mystery Kid"]["Status"] == "position unmapped"


# -- HTML --------------------------------------------------------------------

def test_write_html(evals, config, tmp_path):
    out = tmp_path / "r.html"
    report.write_html(evals, out, config, meta={
        "metric": "weighted_euclidean", "calibration": "effective_range", "min_similarity": 0.8,
    })
    html = out.read_text(encoding="utf-8")
    assert "Closest style: Paolo Maldini (similarity only)" in html
    assert "thin reference pool" in html
    assert "Driving attribute" in html


# -- CLI ---------------------------------------------------------------------

def test_cli_run_writes_reports(config_dir, data_dir, tmp_path):
    rc = main([
        "run",
        "--players", str(data_dir / "players.sample.csv"),
        "--legends", str(data_dir / "legends.sample.json"),
        "--config-dir", str(config_dir),
        "--out-csv", str(tmp_path / "o.csv"),
        "--out-html", str(tmp_path / "o.html"),
        "--quiet",
    ])
    assert rc == 0
    assert (tmp_path / "o.csv").exists()
    assert (tmp_path / "o.html").exists()


def test_cli_metric_override_cosine(config_dir, data_dir, capsys):
    rc = main([
        "run",
        "--players", str(data_dir / "players.sample.csv"),
        "--legends", str(data_dir / "legends.sample.json"),
        "--config-dir", str(config_dir),
        "--metric", "weighted_cosine",
        "--quiet",
    ])
    assert rc == 0
    assert "The Next" in capsys.readouterr().out


def test_cli_missing_file_clean_error(config_dir, data_dir, capsys):
    rc = main([
        "run",
        "--players", str(data_dir / "does_not_exist.csv"),
        "--legends", str(data_dir / "legends.sample.json"),
        "--config-dir", str(config_dir),
        "--quiet",
    ])
    assert rc == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "not found" in err


def test_cli_renamed_columns_clean_error(config_dir, tmp_path, capsys):
    bad = tmp_path / "p.csv"
    bad.write_text("Foo,Bar,Baz\n1,2,3\n")
    rc = main([
        "run",
        "--players", str(bad),
        "--legends", str(config_dir.parent / "data" / "legends.sample.json"),
        "--config-dir", str(config_dir),
        "--quiet",
    ])
    assert rc == 2
    assert "error:" in capsys.readouterr().err


def test_cli_no_command_prints_help():
    assert main([]) == 1


def test_cli_defaults_to_bundled_historical_library_from_other_directory(data_dir, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    args = ["run", "--players", str(data_dir / "players.sample.csv"), "--quiet"]
    assert main(args) == 0
    text = capsys.readouterr().out
    assert main([*args, "--legends", str(data_dir / "legends.historical.json")]) == 0
    assert text == capsys.readouterr().out
    assert "SAMPLE DATA" not in text
