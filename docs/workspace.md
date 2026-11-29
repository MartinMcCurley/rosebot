# Club workspace

The Rangers home screen brings the formation, depth chart, club roster and club analysis together.
Use **Club analysis** to jump to budgets, selection warnings, expiring contracts and a filterable
summary by rated tactical slot. Search and Sessions use community positional Meta. Tactical
rankings use the active slot’s in-possession score. Celtic has its own tab.

## Selection

Selection starts from each player's in-possession positional Meta. The Rangers 2-4-1-3
gives the highlighted FM attributes a 20% share for P, DLF, DM and DLP.
The scoring notes describe the formula and evidence. [Tactical and positional Meta](matchlab_ratings.md)
Squad selection settings control the outfield familiarity minimum, initially 15/20.
The goalkeeper minimum is 20/20. The candidate panel lists both actual positions,
familiarity values and reasons for exclusion or OOP suitability review.

In the Rangers 2-4-1-3, DCL and WBL require the left foot to be at least
as strong as the right. DCR and WBR require the reverse. Both foot ratings
must be known. Equal ratings qualify on either side. A slot stays vacant
when no eligible player is available.

An exact assignment algorithm first maximises filled XI positions, then total fit.
The candidate order breaks equal-score ties deterministically using CA and address.
Pinned starters, reserved backups and manual unavailable overrides constrain the
assignment. Backups are assigned after the XI. A reserved backup cannot also start;
invalid or conflicting decisions report an error rather than silently overriding
the user's choice. Injuries and suspensions are not automatically detected.

Historical role/GRF implementations remain in source control. The app always
uses the community positional model and does not expose an alternative model selector.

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
a profile to update its attributes. Saved raw attributes are rescored for the current IP position. Incomplete snapshots retain their source label.

## Martin's Rangers workspace and Celtic watch

The only manager context is **No Marty No Party at Rangers in FM27** (club UID
1570). The API verifies the manager name, game version and club UID; there is no
career or managed-club switcher. This cannot distinguish another save with exactly
the same manager and club. Gary's Celtic (UID 1569) has a separate, read-only watch
view, squad filters and a top-11 individual Meta comparison. This does not change
Rangers tactics, decisions, recruitment budgets or saved targets.

Data-table headings sort on click or keyboard activation and toggle direction.
Unknowns stay last. Local table choices persist through filtering and reloads.
Search and staff sorting happen before pagination, including search position and
world rank. Action controls and comparison matrices are not sortable headings.

## Persistence and real-world sessions

Browser local storage (`rosebot.workspace.v2`) keeps Martin's decisions under the
fixed `No Marty No Party:FM27:Rangers` key. Existing default Rangers decisions are
copied once without deleting their original scope. Clearing browser storage removes
these decisions; it does not remove the SQLite session history.

Sessions live in `.rosebot/history.sqlite3` in `play_sessions` and
`session_snapshots`. They are not subject to the old 30-refresh retention policy.
Session 1 is Wednesday **11 November 2026**. Its Rangers endpoint is the genuine
23:34:23 capture (in-game 19 September 2026, 32 first-team players), imported from
legacy history. Celtic's genuine archived capture is earlier, at 13:11:03 (in-game
7 September 2026, 71 club players). These are separately dated; do not treat them
as simultaneous endpoints. No missing history or youth development is fabricated.

**Start Session 2** when Martin and Gary next play. **Save current snapshot** and
**Save & finish session** refresh FM and persist both Rangers and Celtic squads,
including youth teams, under the same session number. A failed read leaves the
session open. Reloading the app resumes an active session. Finishing freezes its
endpoint; later refreshes cannot overwrite it. Start/end timestamps record elapsed
time, and notes describe results or training decisions. A refresh never starts a
session. Planned future play is not recorded as an actual session.

Sessions compares a selected endpoint to any earlier session for either club, with
CA, PA, remaining PA minus CA, CA/PA percentage, Meta, growth percentage, raw
attribute changes and a player trajectory. Stable player keys survive address
changes. Both endpoints are rescored with the same current Match Lab weights;
Meta development uses the underlying attribute index and fixes the earlier player's
position. Changes in the world leader or in a player's position cannot create
attribute growth. Live Meta uses the loaded world's positional or tactical leader as 99.
Newly tracked players are not automatically described as new signings; the first
Rangers baseline covers fewer teams than future reads. The Sessions view works
without an attached game, but capturing requires the verified live Rangers save.

## Worldwide players, staff and searchable clubs

Session saves also preserve a compressed endpoint in `growth_endpoints` for:

- Worldwide players with PA **145 or above**. Previously tracked players remain
  tracked if PA falls below the threshold. Rangers and Celtic player histories
  always include their entire club squads, regardless of PA.
- Staff with PA **170 or above**, every Rangers/Celtic staff member regardless
  of PA, and previously tracked staff. Staff use the dated FMSuperScout export,
  not the live player scanner.

The genuine 11 November archive provides 2,772 world players in the first
baseline (about 0.5 MB compressed). The 15 November staff export provides a
separate reference of 2,640 staff (about 0.23 MB compressed). That staff reference
is explicitly outside Session 1; it is never presented as a play session.
Staff growth uses CA, PA and 1–20 exported attributes, not player Meta. A repeated,
older, or same-game-date staff export does not claim measured growth. Refresh
FMSuperScout before saving a session to obtain newer staff observations. Player
snapshots can still be saved if staff export is unavailable, with a visible warning.

Large growth tables filter and sort the complete tracked pool on the server before
paging 100 rows. Only the latest world/staff endpoint per active session is kept;
completed endpoints are immutable. Both tables preserve stable identities,
source timestamps and individual trajectories. Staff are initially shown for
Rangers, with Celtic and the full tracked pool available as small scope choices.

The Staff view's club filter is a searchable picker with at most 12 matching
suggestions. Rangers, Celtic and unattached staff are quick choices; typing a club
name and choosing a result replaces the previous club filter. Keyboard navigation,
clear filters and saved presets preserve the selected club.

## Checks

Run these from the repository root:

```
python -m unittest discover -s agent -p test_growth.py
python -m unittest discover -s agent -p test_sessions.py
python -m unittest discover -s agent -p test_workspace.py
python -m unittest discover -s agent -p test_tactic_config.py
python -m unittest discover -s agent -p test_ratings.py
python -m unittest discover -s agent -p test_builds.py
```

Live browser QA covers sortable headings, filters, player links after sorting,
Rangers manager locking, Celtic watch, session lifecycle and persistence, authentic
baselines, world growth paging, staff-source freshness and the searchable club picker.
Responsive checks cover widths 320, 390, 768, 1024 and 1440 pixels, with card/text
overlap checks on the pitch and scrollable wide data tables.
