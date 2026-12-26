# The Next…

Open **The Next** in Rosebot to see which young players in the selected FM27 career have earned a legend comparison. Choose a snapshot or open a player's name to see the reference, their closest alternative and their development across game dates. The same Python matcher produces standalone CSV and HTML reports.

The seven historical striker profiles include Ally McCoist at Rangers aged 21 and Ronaldo Nazário at PSV aged 17. These two profiles come from retrospective databases. Other references include ratings transcribed from contemporary game screens. The separate sample library demonstrates scouting notes. [Sources and editions](data/HISTORICAL_SOURCES.md) · [FM27 roadmap](ROADMAP.md)

## Quick start

Run these PowerShell commands from the `thenext` directory with Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

$players = @(
    '..\exports\Rosebot-Age15-20-PA145plus-2027-03-24-part-1.json'
    '..\exports\Rosebot-Age15-20-PA145plus-2027-03-24-part-2.json'
)
.\.venv\Scripts\python.exe -m next_mod.cli run --players $players --legends data/legends.historical.json --out-csv out/report.csv --out-html out/report.html
```

The example compares all 806 players from the Rangers prospect shortlist on 24 March 2027 together. To replay another date, download its prospect parts from **Snapshots** in Rosebot and put their paths in `$players`. A single saved-targets export from the **Shortlist** tab also works. Open `out/report.html` to see the closest legend, the attributes that drove the comparison and the size of the position group. The CSV includes eligibility outcomes for players who did not receive a label.

You can also try the shipped `data/players.sample.csv` or `data/players.sample.html`. These tables omit PA, so the report marks their comparisons as similarity only.

## How a player earns a label

1. For a Rosebot shortlist or a CSV/HTML table with a PA column, the player must have a known age in the configured window (default 15–20 inclusive) and a valid potential ability (PA, 1–200) at or above the configured minimum. The default of 145 follows Rosebot’s worldwide tracking policy. It is an analyst choice. [Rosebot tracking policy](../docs/workspace.md)
2. Each established position maps to a legend group. For Rosebot data that means familiarity of at least 15/20. A player can qualify in several groups. The report names the group that produced the strongest comparison. [Rosebot scouting definitions](../docs/scouting.md)
3. Within a group, the engine compares visible technical or goalkeeping, mental and physical attributes on the FM display scale of 1–20. A missing value on either side removes that attribute from the pair and adjusts the distance denominator. At least 70% of the configured weight must remain by default. Matching on named FM player traits such as preferred moves awaits verified data.
4. The closest sourced reference must clear its PA floor, reach 80% resemblance and lead the next scorable reference by at least two percentage points. At least two sourced references must be scorable in the winning position group. A closer reference with an unmet floor remains a scouting note. The configured PA floors are 145 for a club favourite, 160 for a club or national great, 170 for a world-class great and 180 for an all-time great. Each legend can override its tier floor, subject to the global minimum. These are analyst choices.
5. At most **three** qualifying players per legend earn a headline in one career capture or CLI cohort. The matcher orders them by full-precision resemblance, then lead over the runner-up and stable player identity. Additional players keep a scouting note. The next snapshot has its own allocation. Always pass the complete cohort when reproducing label counts.

A legacy table without a PA column runs in similarity-only mode. Its strong comparisons carry a “similarity only” qualifier. Pass `--min-pa 145` to require age and PA explicitly on any input. Missing or invalid PA then produces an eligibility outcome.

### Reading the score

The default weighted Euclidean metric compares attribute levels on a fixed 1–20 scale (`full_range`). A player's resemblance to an unchanged reference is comparable across captures using the same model. Weighted cosine compares profile shape. The CLI also supports cohort-dependent `effective_range` and `zscore` for analysis.

The report shows pool size, the closest alternative, leading attributes and the biggest weighted difference. A lone candidate can earn a scouting note. The squad percentile ranks a player's best resemblance against other evaluated players in that run.

### Career histories and legends

Rosebot records each career and capture once, including the model version. Select an earlier date in a player's history to inspect that observation. Later snapshots continue to record development for previously followed players who are still observable. The worldwide youth shortlist uses PA 145+. Future captures also keep the manager's own club youth aged 15–20 across PA levels.

To recognise a player who went on to become a great, open their archived youth observation and choose **Use this youth profile as a career legend**. Select an established position and a tier. The chosen reference enters the comparison pool after the latest archived game date in that career. A player's own record is excluded from their comparisons.

### Example of position weighting

Consider a player with Tackling 18, Finishing 10 and Pace 10. In this synthetic example, a flat comparison favours the second profile. Giving Tackling five times the weight makes the first profile closer.

| Reference | Tackling | Finishing | Pace |
|---|---:|---:|---:|
| Defender | 18 | 2 | 2 |
| Attacker | 10 | 10 | 10 |

The engine regression exercises this ranking change. [Weighting test](tests/test_engine.py)

## Bring your own data

### Players

Use a version 1 `rosebot-shortlist` JSON export from the Shortlist tab. The adapter reads display-scale `attributes` and per-position familiarity. The separate `raw` values are on a 1–100 scale. The current Rosebot population covers men's players in supported FM27 builds. The build checks, visible-attribute comparisons and limits on hidden-field validation are recorded in the parent project. [FM27 reader evidence](../docs/fm27_upgrade.md)

To replay a split shortlist, pass every part after one `--players` option. The CLI checks that the parts have the same nonempty career scope and in-game date, and that every player key appears once. It reads the date from the players’ `captured` fields or the snapshot’s `game_date` field. All parts contribute to a single calibration and set of squad percentiles.

Existing CSV and HTML tables remain usable. A name column is required. Include age, position, PA and visible attribute columns for a high-potential comparison. The column map accepts FM abbreviations such as `Tck` and `Pac` and full canonical attribute names. For a different layout, edit `config/column_map.json`. A range such as `12-16` becomes its midpoint by default. Blanks, dashes and stars count as missing. The loader reports unrecognised columns.

### Legends

Supply JSON or CSV. The following fictional profile illustrates the JSON schema. A real profile needs enough known attributes to clear the configured weight floor.

```json
[
  {
    "id": "example_striker",
    "name": "Example Striker",
    "position_group": "ST",
    "snapshot_age": 18,
    "reference_kind": "illustrative",
    "tier": "club_great",
    "era": "Illustrative example",
    "attributes": { "Finishing": 16, "First Touch": 14, "Off the Ball": 15 }
  }
]
```

Use canonical attribute names and values of 1–20. The accepted groups are GK, DC, DLR, DM, MC, AMC, AMLR and ST. The loader warns about snapshot ages outside 15–21. CSV uses the same metadata columns plus one column per attribute. For real comparisons, keep the historical source, game edition or database version, and snapshot age alongside each profile.

Qualifying historical entries use `reference_kind: historical` and a nonempty `source`. A numeric `min_pa` overrides the tier default.

## Configuration

| File in `config/` | Purpose |
|---|---|
| `attributes.json` | Canonical visible attributes for outfield players and goalkeepers |
| `position_map.json` | FM position strings and their comparison groups |
| `weights.json` | Analyst-selected resemblance weights by position |
| `column_map.json` | Tabular export headers and canonical names |
| `scoring.json` | Age window, PA floor, similarity threshold, calibration, pool and coverage settings |

Use `next-mod run --help` for all options. CLI overrides apply to that run.

```text
next-mod run --players FILE [FILE ...] [--legends FILE] [options]

  --players FILE [FILE ...]     Rosebot shortlist parts, or one CSV or HTML export
  --legends FILE                Custom JSON or CSV. Defaults to the historical library.
  --config-dir DIR              Config directory
  --metric M                    weighted_euclidean | weighted_cosine
  --calibration C               full_range | effective_range | zscore
  --min-age N / --max-age N     Inclusive age limits
  --min-pa N                    Require known age and PA, with PA at least N
  --min-similarity F            Strong-match threshold, 0..1
  --min-winner-margin F         Minimum lead in similarity units, default 0.02
  --max-labels-per-legend N     Maximum headlines for the same legend, default 3
  --top-n K                     Number of other matches to display
  --range-mode MODE             midpoint | missing
  --out-csv PATH                CSV report
  --out-html PATH               HTML report
  --quiet                       Suppress data-quality warnings
```

## Development

Run from `thenext` after installing the development dependencies.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest --cov=next_mod.engine
dotnet test engine-csharp/TheNext.Engine.Tests/TheNext.Engine.Tests.csproj
```

The Python engine lives in `src/next_mod/engine.py`, ingestion in `loaders.py`, and presentation in `report.py` and `cli.py`. The sample data generator is `scripts/gen_sample_data.py`. The offline C# tests cover the original similarity engine. The Python companion owns FM27 shortlist ingestion and PA eligibility. The old FM26 plugin remains a historical smoke test. [C# engine and tests](engine-csharp/README.md)
