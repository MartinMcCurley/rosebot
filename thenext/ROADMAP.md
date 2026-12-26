# The Next… for Football Manager 27

Restore the feel of the FM24-era legend comparison. A young, high-potential forward who resembles Ally McCoist can earn **“The Next Ally McCoist”**. The first historical library includes early Rangers McCoist, with a 160 PA floor, and PSV's Ronaldo Nazário, with a 180 floor. Their ratings come from community reconstructions. The McCoist reference is age 21. The original game's selection rules are unknown. [Sources, editions and limitations](data/HISTORICAL_SOURCES.md)

## 1. What Rosebot has established

| Source | Observation | Limit for this feature |
| --- | --- | --- |
| FM27 27.0.1+2503222, Rangers | Emmanuel Fernandez's displayed technical, mental and physical attributes, date of birth and position matched the read. | The visible panel checks covered individual players. Hidden PA has range and cross-capture checks only. |
| FM27 27.1.0+2505117, Rangers | All 107 tracked players matched the earlier 10 October capture on CA, PA, raw attributes, positions and DOB. The diagnostic retained 159,683 men's records. | Repeating a read checks consistency. Independent editor verification of PA remains open. |
| FM27 27.1.1+2511875, Billericay | Attach retained 144,106 men's records and the clock matched the displayed 1 June 2027 save date. | Live day rollover on this build remains unverified. Future builds need their own Rosebot compatibility checks. |
| Rangers portable shortlist, in-game 10 October 2026 | Two files contain 500 and 389 players, with 889 distinct UIDs. Ages range from 16 to 21 and PA from 145 to 195. | The shortlist was preselected for youth and potential. Its distribution cannot calibrate a population-wide threshold. The export does not identify the exact game build. |
| Rangers calendar baseline, 24 March 2027, FM27 27.1.1+2511875 | Of 806 prospects, three earned a Lukaku headline and 14 further prospects qualified for his three places. No one earned a McCoist or Ronaldo headline. | One career and seven sourced striker profiles. The cap measures competition for each name in that capture. |

The historical FM26 mapping notes predate Rosebot's FM27 reader. Rosebot owns build recognition, save-date handling, player enumeration and conversion into display attributes. The Next consumes that output. [Build validation and limits](../docs/fm27_upgrade.md) · [Reader](../RoseAI/src/rose_scanner/fm26.py) · [Rangers shortlist part 1](../exports/Rosebot-U21-PA145plus-2026-10-10-part-1.json) · [Part 2](../exports/Rosebot-U21-PA145plus-2026-10-10-part-2.json)

## 2. How a comparison reaches the user

1. Open **Snapshots** in Rosebot, select the in-game date and download the prospect shortlist parts. Each part holds up to 500 players. The archive starts with a dated baseline, then tracks 1 January and 1 June. The Shortlist tab also exports individually saved targets. Both routes produce **Rosebot shortlist JSON**. [Calendar archive](../docs/workspace.md#calendar-snapshots) · [Portable export format](../RoseAI/ui/shortlist.js)
2. Run `next-mod run --players part1.json part2.json --legends legends.json` for a split prospect list. All parts share one calibration and percentile distribution. The CLI verifies the career scope, observed in-game date and player keys across all parts. A single JSON, CSV or HTML player file also works. [CLI walkthrough](README.md)
3. Open **The Next** for a dated list of headlines and scouting notes. The player drawer opens the same career timeline. Native FM27 profile or news presentation remains a later milestone.

## 3. Data contracts

### 3.1 Attributes

Use the displayed 1–20 values in the shortlist's `attributes` dictionary. Rosebot also exports a higher-resolution `raw` dictionary and model-specific `meta` values, each with a different scale. The adapter maps reader names such as `OffTheBall`, `FreeKicks` and `TendencyToPunch` to the comparison namespace. Outfield comparisons use technical, mental and physical attributes. Goalkeepers use goalkeeping, mental and physical attributes. [Canonical names](config/attributes.json)

Playing style is currently represented by the attribute profile and position group. Named FM player traits (preferred moves) require verified samples on both sides. They remain a separate research item. [Outstanding reader fields](../docs/scouting.md)

### 3.2 Legend snapshots

Supply JSON or CSV with a unique `id`, `name`, `position_group`, `snapshot_age`, optional `era` and named attributes on the 1–20 scale. The loader validates groups, names and values. It warns about recorded ages outside 15–21. For real labels, document who supplied each snapshot, game or database edition, age at that date, and which attributes were actually available. The reference age should describe the player at that stage of his career. Comparing a teenage striker with a peak-career McCoist would answer a different question.

The historical library stores each youth profile’s age, edition, source and configurable legend tier. Illustrative profiles can produce scouting notes. Career profiles use the player’s own archived youth attributes and an explicit designation by the manager. [Historical library](data/legends.historical.json) · [Legend loader](src/next_mod/loaders.py) · [Illustrative data](data/legends.sample.json)

### 3.3 Player input and potential

| Input | Eligibility and interpretation |
| --- | --- |
| Rosebot portable shortlist JSON v1 | Read the `players` array from a `rosebot-shortlist` envelope. Require known age within the configured window (15–20 inclusive by default) and known PA at or above the floor (145 by default). Missing or unresolved PA, including values above 200, cannot qualify a player. |
| CSV / HTML | A mapped PA column enables the same potential gate. Legacy exports without PA support a similarity-only report. Supplying `--min-pa` explicitly enforces potential eligibility on every input, including tables without PA. |

The default PA floor is an analyst choice taken from the Rangers shortlist selection. It is configurable with `--min-pa`. PA determines eligibility. Increasing PA above the floor gives no bonus to resemblance. The snapshot's age is the age at capture. A later wall-clock date must not change an offline report. [Export mapping](config/column_map.json) · [PA sentinel observations](../docs/fm27_upgrade.md)

### 3.4 Position groups

The engine supports GK, DC, DLR, DM, MC, AMC, AMLR and ST. Rosebot supplies familiarity per position. The adapter uses established positions (familiarity 15–20), following Rosebot's scouting convention. The CSV/HTML loader also accepts display strings such as `D (C)` and `M/AM (R)`. For players with several groups, report which group produced the winning match. [Position map](config/position_map.json) · [Scouting conventions](../docs/scouting.md)

## 4. Similarity engine

### 4.1 Pipeline

For each eligible player, compare against the legends in each shared position group. Keep comparisons with sufficient known attributes, rank by similarity, and use the best score across the groups. A headline requires a sourced youth reference, the legend’s PA floor, at least 0.80 resemblance, two scorable sourced references in the winning group and at least 0.02 lead over the closest alternative. Additional qualifying players beyond the three strongest for that legend receive scouting notes. Full-precision similarity, lead over the runner-up and stable player identity determine priority. Each game date has its own allocation. The four default tiers use PA 145, 160, 170 and 180. These cutoffs and the headline limit are scouting policy. [Python engine](src/next_mod/engine.py)

### 4.2 Distance

The default similarity is `1 − sqrt(sum(w × (p − l)²) / sum(w))`, using normalized player and legend values and summing over attributes known on both sides. Weighted cosine is also available. [Scoring configuration](config/scoring.json)

### 4.3 Position weights

The position profiles describe what the analyst wants the comparison to emphasize, for example Finishing and Off the Ball for ST. These weights and thresholds are starting choices for measuring resemblance. FM27 studies by Harvestgreen22 and positional studies summarized by Rosebot measure match outcomes under particular interventions. Validation of legend identity needs observed profiles and independently judged matches. [Comparison weights](config/weights.json) · [Research, measures and limitations](../docs/matchlab_ratings.md)

### 4.4 Missing values

Drop dimensions missing on either side and rebuild the weight denominator over the retained dimensions. The default requires 70% of the group's total attribute weight to be known. For CSV/HTML the parser can use the midpoint of a scouted range or treat it as missing. Blanks and stars supply no numeric attribute value.

### 4.5 Calibration and reporting

Career snapshots and the CLI use a fixed 1–20 scale. The CLI also offers cohort-dependent `effective_range` and `zscore`. Load every part together to reproduce the full cohort’s ranks and three-per-legend limit. The timeline preserves original results, including the model version. Later changes to the library or scoring appear on later captures. [Archive implementation](../RoseAI/ui/next_archive.py)

## 5. Companion milestones

| Milestone | Status | Acceptance evidence |
| --- | --- | --- |
| M1–M4 — Schemas, ingestion, engine and reporting | Implemented | Python loaders support legends and CSV/HTML player exports. Matching, explanatory output and error paths have fixtures. |
| M5 — Tuning and regression | Fixture tests implemented. Real-save calibration open. | Hand-built cases exercise rankings, coverage, ties and weak matches. Review plausible matches and near misses against sourced legends before selecting a production cutoff. |
| M6 — Packaging and walkthrough | Implemented | Editable Python package, `next-mod run`, sample inputs and report walkthrough. |
| M8 — FM27 player data | Implemented and replayed offline | Both Rangers exports produced CSV and HTML reports through the CLI. Of 889 players, 674 passed the default age and PA gates and 215 were aged 21. Tests cover low, missing and unresolved PA, display-scale attributes and multi-position players. |
| M9 — C# engine port | Baseline port and golden fixtures exist | CoreCLR tests cover the Phase 1 similarity engine. FM27 source adaptation, potential eligibility and native presentation use separate acceptance checks. [Port and regression suite](engine-csharp/README.md) |

## 6. From a report to a player label

1. **Validate the historical striker pool.** The first sourced youth ratings are available. Review strong, weak, capped and absent matches in a held-out save. Include high-PA strikers with dissimilar attributes and close lookalikes below the PA floor. Record position, age gap, coverage and pool size with each judgement.
2. **M10a — Rosebot integration and career legends, implemented.** The workspace lists dated comparisons, alternatives and differences. The player drawer links to development history, including subsequent observations after the youth window. A manager can designate an archived player aged 15–20 as a future comparison reference. Each dated run and designated reference belongs to one career.
3. **M7 / M10b — Validate native FM27 presentation.** A legacy FM26 BepInEx smoke-test project exists. Before planning a native profile label or news item, establish FM27 runtime compatibility and verify a display surface on a named build. Native installation and game-side display remain unverified. [Existing smoke test](engine-csharp/TheNext.Plugin/Plugin.cs)
4. **M11 — Package the verified delivery path.** Keep the legend dataset replaceable, record the tested game build and document refresh behaviour. For an in-game edition, verify compatibility and recovery after a game update before distributing it.
