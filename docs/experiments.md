# Controlled match experiments

Open **Experiments** in Rosebot to compare recommendations using the native
FM Tactics Lab engine. This research workspace is independent of the default
community positional Meta ratings. It never writes to the running game or changes rating
weights automatically.

The adapter targets [FM Tactics Lab v1114](https://github.com/lqf0624/fm-tactics-lab/releases/tag/v1114),
reviewed at commit `cdda4be7280aa74681f015c02be77d7b47eacc4a`.
It uses the release's loopback HTTP API and rejects incompatible versions,
unverified native engines, and changed engine fingerprints.

## Setup

Use **Set up / start v1114**, or run:

```powershell
python agent/setup_tactics_lab.py --start
```

The helper discovers the local Steam installation. If necessary, pass
`--game-root "C:/path/to/Football Manager 27"`. It verifies the pinned release
SHA-256 before extracting or starting anything. A compatible installed FM27
and Steam session are required for native simulation. The default service is
`http://127.0.0.1:18765`; Rosebot accepts only direct loopback URLs.
Setup output is in `.rosebot/tactics-lab-setup.log`; native service logs are in
`.rosebot/tactics-lab/`. Downloaded runtime assets stay in ignored local data.

## Inputs and review

1. Choose an experiment workspace name. Sources and history are grouped by
   this name; it is a label, not automatic save identity detection.
2. Import a complete native scenario JSON (schema 3 or 4), a tactic FMF, or a
   supported career save. Review both teams, both possession phases, roles,
   mentality, team/individual instructions, starters, set pieces and profiles.
3. **Verify reviewed inputs** records the exact scenario hash. Verification
   means the user reviewed the inputs; it does not certify a career match.
4. To add opponents, select the baseline first and use the JSON option to keep
   its tested team. Every selected fixture must have the same tested team.

**FMF contains tactic settings, not a squad.** An FMF import keeps the selected
base scenario's players, set pieces and taker lists. Without a selected base,
it uses the native demo scenario. Never treat that roster as your career squad.
The preview exposes retained fields and provenance. The imported shape can
also be saved for a club's Rosebot analysis; this does not change FM.

Career save parsing is provided by Tactics Lab. On 15 November 2026 its v1114
reader rejected both local `No Marty No Party McCurley - Rangers.fm` and
`JobsOnTheLine.fm` with **“FM27 summary does not fit its structured clock
layout”**. These files were not modified. Their complete roster/tactic import
and a real Rangers benchmark remain unverified. FMF import works independently,
but cannot recover missing roster data. No guessed parser offsets are used.

Live refresh creates a new, unverified snapshot. It requires a unique source
UID and each player's own imported native profile. It updates attributes and
known personal fields while retaining the imported traits and weight; review
the snapshot date. A shortlist target also needs its own verified profile.

## Questions you can test

| Experiment | Baseline and changes |
| --- | --- |
| XI selection | GRF vs role profiles vs community positional Meta, each assigning an XI from the same active roster and phase positions |
| Attributes | Current XI vs one attribute at a time at explicit target levels |
| Familiarity | Current XI vs explicit positional familiarity levels, with ability attributes held fixed |
| Replacement | Current XI vs one starter replaced by each candidate's complete profile |

Selection uses Rosebot's eligibility and whole-XI assignment logic. Its candidate
pool is the equal-size match roster, not an unlimited career squad. Missing
attributes or eligible players fail explicitly. Replacements preserve the
candidate's hidden attributes, feet and traits; they do not borrow the incumbent's
profile. Stored fees and current wages are contextual estimates, not agreed
transfer terms.

Attribute and familiarity effects apply to the tested player, role, range and
opponents. Per-point results are finite differences, not universal weights or
predictions of training gains. The API supports multiple slots; the UI designs
one starter's sweep at a time. At most 48 changes, 12 fixtures, 1,200 batches and
100,000 matches are permitted per experiment.

## Controlled conditions

Both teams have the same active roster size (11–23). Venue-specific carrier IDs
are remapped, excluded reserves are padded only for the native format, and their
captain/taker priorities are removed. Both teams start with condition and
sharpness 10,000, fatigue zero, morale 20, team cohesion 80 and club cohesion 100.
Opponent instructions and specific marking are neutralized in every variant
and venue to avoid stale player-index targets. Review these assumptions in the
frozen plan; they differ from a normal career match.

Every change shares the same baseline, opponents, venues and seeds. Exploration
and validation use disjoint pre-registered seed ranges. The native validator
normalizes all scenarios **before** their final hashes are frozen. A plan cannot
be edited after creation; create another experiment to change it.
XI comparisons also record each selected player, the selection policy version
and a hash of the loaded scoring coefficients.

## Running and interpreting results

Preview the plan before running. Pause retains finished matches. Resume uses
saved native job IDs and submission names to recover work after a server restart
or uncertain submission, instead of blindly submitting duplicate batches.
Only one Rosebot experiment runs at once. An independently running native batch
may need to finish before Rosebot can submit its next job.

The report shows validation W/D/L, average goals, xG and points, plus paired
changes and uncertainty. The primary outcome is **xG difference**. A seed's
paired effects are averaged over the fixed opponent/venue contexts before
resampling, so repeated contexts do not inflate the independent sample size.
Approximate percentile-bootstrap 95% intervals use a Bonferroni adjustment over
all pre-registered changes. Goals and points are descriptive secondary outcomes.

“Supported in tested setup” requires complete exploration and validation pairs,
at least 30 independent validation seeds, a positive exploration effect, and a
validation lower bound above the preselected useful-effect threshold. That is
a minimum gate, not a guarantee of precision or generalization. Small runs can
only be promising, inconclusive, worse, or incomplete. Missing and failed
matches remain visible and cannot produce supported evidence. Repeatedly
redesigning experiments after viewing results requires another independent
validation run; correction within one plan does not correct across plans.

Native results must match exact scenario hashes, seeds, variant and engine
DLL/host/resource fingerprints. Incomplete matches and invalid scores/xG are
excluded and counted. Mixed engines, duplicate seeds and conflicting reimports
are rejected. Export the frozen plan and receipts for audit, or export an
individual task and import its complete native result package.

## Storage and checks

Sources, plans and receipts live in `.rosebot/experiments.sqlite3`. Connector
settings live in `.rosebot/experiment-settings.json`. `ROSE_EXPERIMENT_DB`
overrides the database path for isolated tests. No proprietary runtime or career
data is committed to the repository.

```powershell
python -m unittest agent.test_experiments agent.test_matchlab agent.test_workspace agent.test_tactic_config -q
node --check RoseAI/ui/experiments.js
```

Regression tests use synthetic inputs and need no game installation. Native
integration and browser checks use a separate temporary database and explicitly
label synthetic squads; their outcomes are workflow evidence, not football
recommendations.
