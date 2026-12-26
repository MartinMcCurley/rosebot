"""Command-line entry point: ``next-mod run --players ... --legends ...``.

Loads config, applies CLI overrides, ingests data, runs the engine, and emits a console
table plus optional CSV/HTML reports. Expected errors are printed as a single readable
line (no traceback), per the ROADMAP acceptance criteria.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

from .config import VALID_CALIBRATIONS, VALID_METRICS, Config
from .engine import evaluate_all
from .errors import NextModError
from . import report

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
DEFAULT_LEGENDS = DEFAULT_CONFIG_DIR.parent / "data" / "legends.historical.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="next-mod",
        description="Compare young FM27 players with legend profiles using Rosebot shortlist snapshots.",
    )
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="Run a match report over a player export + legends file.")
    run.add_argument("--players", required=True, nargs="+", type=Path, metavar="FILE",
                     help="Rosebot shortlist JSON part(s) from one career and game date, "
                          "or one tabular player export (.csv or .html).")
    run.add_argument("--legends", type=Path, default=DEFAULT_LEGENDS,
                     help="Legends dataset (.json or .csv). The bundled historical library is the default.")
    run.add_argument("--config-dir", type=Path, default=DEFAULT_CONFIG_DIR,
                     help=f"Config directory (default: {DEFAULT_CONFIG_DIR}).")
    run.add_argument("--metric", choices=VALID_METRICS, help="Override scoring metric.")
    run.add_argument("--calibration", choices=VALID_CALIBRATIONS,
                     help="Fixed full_range is the default for comparable scores across dates. "
                          "effective_range and zscore depend on the input cohort.")
    run.add_argument("--max-age", type=int, help="Override the maximum player age.")
    run.add_argument("--min-age", type=int, help="Override the minimum player age.")
    run.add_argument("--min-pa", type=int,
                     help="Require known age and PA at or above this floor (1..200). "
                          "Rosebot and tables with PA use the configured floor automatically.")
    run.add_argument("--min-similarity", type=float,
                     help="Override the strong-match threshold (0..1).")
    run.add_argument("--min-winner-margin", type=float,
                     help="Minimum lead over the runner-up (e.g. 0.02 for two percentage points).")
    run.add_argument("--max-labels-per-legend", type=int,
                     help="Maximum active headlines for one legend in this cohort (default 3).")
    run.add_argument("--top-n", type=int, help="Number of alternative matches to show.")
    run.add_argument("--range-mode", choices=["midpoint", "missing"], default="midpoint",
                     help="How to treat scouted ranges like '12-16' (default: midpoint).")
    run.add_argument("--out-csv", type=Path, help="Write a CSV report to this path.")
    run.add_argument("--out-html", type=Path, help="Write an HTML report to this path.")
    run.add_argument("--quiet", action="store_true", help="Suppress data-quality warnings.")
    return parser


def _apply_overrides(config: Config, args: argparse.Namespace) -> Config:
    s = config.scoring
    changes = {}
    if args.metric:
        changes["metric"] = args.metric
    if args.calibration:
        changes["calibration"] = args.calibration
    if args.max_age is not None:
        changes["max_age"] = args.max_age
    if args.min_age is not None:
        changes["min_age"] = args.min_age
    if args.min_pa is not None:
        changes["min_pa"] = args.min_pa
    if args.min_similarity is not None:
        changes["min_similarity"] = args.min_similarity
    if args.min_winner_margin is not None:
        changes["min_winner_margin"] = args.min_winner_margin
    if args.max_labels_per_legend is not None:
        changes["max_labels_per_legend"] = args.max_labels_per_legend
    if args.top_n is not None:
        changes["top_n"] = args.top_n
    if not changes:
        return config
    new_scoring = dataclasses.replace(s, **changes)
    new_scoring.validate()
    return dataclasses.replace(config, scoring=new_scoring)


def run_command(args: argparse.Namespace) -> int:
    # Imported here so a bad config surfaces as a clean error, not an import-time crash.
    from .loaders import load_legends, load_players

    config = Config.from_dir(args.config_dir)
    config = _apply_overrides(config, args)

    player_load = load_players(args.players, config, range_mode=args.range_mode)
    if args.min_pa is not None:
        for player in player_load.players:
            player.requires_potential = True
    legend_load = load_legends(args.legends, config)

    if not args.quiet:
        for w in player_load.warnings + legend_load.warnings:
            print(f"warning: {w}", file=sys.stderr)
        if player_load.unmapped_columns:
            cols = ", ".join(sorted(set(player_load.unmapped_columns)))
            print(f"note: {len(set(player_load.unmapped_columns))} unmapped export "
                  f"column(s) ignored: {cols}", file=sys.stderr)

    evals = evaluate_all(player_load.players, legend_load.legends, config)

    console = report.format_console(evals, config)
    try:
        sys.stdout.write(console)
    except UnicodeEncodeError:
        # Redirected Windows consoles can use a code page that omits player names.
        encoding = sys.stdout.encoding or "ascii"
        sys.stdout.write(console.encode(encoding, errors="backslashreplace").decode(encoding))

    meta = {
        "metric": config.scoring.metric,
        "calibration": config.scoring.calibration,
        "min_similarity": config.scoring.min_similarity,
    }
    if args.out_csv:
        report.write_csv(evals, args.out_csv, config)
        print(f"wrote CSV report: {args.out_csv}")
    if args.out_html:
        report.write_html(evals, args.out_html, config, meta=meta)
        print(f"wrote HTML report: {args.out_html}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "run":
        parser.print_help()
        return 1
    try:
        return run_command(args)
    except NextModError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: file not found: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
