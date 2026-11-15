# Club workspace

The app separates Overview, Squad & tactics, Recruitment, Shortlist & compare,
Player search and Changes. These are local planning tools; nothing writes to FM.

## Selection

The `phase-v2` policy lives in `RoseAI/ui/selection.py`. Match Lab 13b supplies
all active attribute scores and selection fit. Tactical fit is the mean of the
two phase scores:

- Attacking factor: attacking-position familiarity / 20.
- Different defensive position: 0.75 + 0.25 × defensive familiarity / 20.
- Same position in both phases: the attacking factor for both.

These are explicit Rosebot assumptions, not empirically measured FM penalties.
Starting players need familiarity 15+ in the attacking position and all attributes
required by the chosen scoring model. Low familiarity in a different defensive
position produces a warning. Recruitment may use a stricter attacking threshold.
The candidate panel reports both phase scores, factors, exclusions and warnings.

An exact assignment algorithm first maximises filled XI positions, then total fit.
The candidate order breaks equal-score ties deterministically using CA and address.
Pinned starters, reserved backups and manual unavailable overrides constrain the
assignment. Backups are assigned after the XI. A reserved backup cannot also start;
invalid or conflicting decisions report an error rather than silently overriding
the user's choice. Injuries and suspensions are not automatically detected.

Historical role/GRF implementations remain in source control. The app always
uses Match Lab 13b and does not expose an alternative model selector.

Tactics remain explicitly configured. Update phase positions when changing tactics
in FM. An analysis carries its own shape and model; concurrent requests cannot
replace another analysis's global shape or scoring model.

## Recruitment and shared budgets

Stored fees, current wages and contract dates are observations. Transfer acceptance,
interest, loan availability and future development remain estimates to verify in FM.
Plan all arrivals and departures together in Recruitment. Enter proposed fees and
weekly wage commitments, including loan fees and wage contributions. Blank means
unknown; zero is a known zero. Unknown costs prevent a definitive affordability
claim. Optional projected departures add estimated proceeds and wage releases only
when enabled; the result is labelled conditional. A fee contingency can be reserved.
Signing bonuses, agent fees, instalment structures and the board's retained share
of sale proceeds must be reflected in the entered costs; they are not decoded.

Save candidates, dismiss recommendations with a reason, and compare up to three
players including squad incumbents. Saved comparisons are dated snapshots. Refresh
a profile to update it; fit from a different tactic or model is labelled stale.

## Persistence and freshness

Browser local storage (`rosebot.workspace.v2`) holds the chosen view, theme,
filters, model, tactic, selection decisions, shortlist, comparisons and move plan.
Decisions are scoped by the user-entered career name, game version and club label.
Use a distinct career name for each save; a save-file identity is not auto-detected.
Clearing browser storage removes these decisions.

Analysis snapshots are stored on this computer in `.rosebot/history.sqlite3`,
ignored by Git. The backend scope includes game, club UID and career name. It keeps
up to 30 snapshots per scope, recording squad attributes, CA/PA, values, wages,
contracts and recommendation titles. The Changes view compares the latest two and
lists recorded snapshots. A new attach/update creates a new snapshot on the next
analysis. Reanalysing the same loaded snapshot does not fabricate development;
recommendations reflect the first analysis recorded for that snapshot.

Live reads and refreshes share a lock for consistent data. The browser ignores
superseded analysis/player/plan responses and clears stale panels on career changes.

## Checks

Run these from the repository root:

```
python -m unittest discover -s agent -p test_workspace.py
python -m unittest discover -s agent -p test_tactic_config.py
python -m unittest discover -s agent -p test_ratings.py
python -m unittest discover -s agent -p test_builds.py
```

Live browser QA covers both pitch phases, pins, availability, model switching,
shortlists, comparisons, dismissals, shared budgets, persistence and career scope.
Responsive checks cover widths 320, 390, 768, 1024 and 1440 pixels, with card/text
overlap checks on the pitch and scrollable wide data tables.
