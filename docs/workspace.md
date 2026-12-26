# Club workspace

The Rangers home screen brings the formation, depth chart, club roster and club analysis together.
Use **Club analysis** to jump to budgets, selection warnings, expiring contracts and a filterable
summary by rated tactical slot. Search and Shortlist show current and potential
scores for a tactical role and a position. Sessions track positional and role development.
Celtic has its own tab.

## Calendar snapshots

Open **Snapshots** in either career to browse the saved player and staff rankings. With Rosebot running and attached to FM27, a background check reads the in-game clock. The first capture establishes a baseline. Later captures follow **1 January and 1 June**. If Rosebot misses a date, it records the latest crossed boundary and the actual date it observed. Reopening the app or loading an older save preserves the existing history. Each career has its own `.rosebot` data directory and `season_snapshots.sqlite3` archive.

Each list contains up to 100 people, ordered by current ability, then potential ability and stable identity. This is an analyst choice. The player list covers the loaded men's population. The staff view names the source and its coverage for each capture. On supported builds the reader ranks live staff and player/staff records. A dated career-matched staff export or the manager's filtered Staff Recruitment list can also supply records. Missing staff are flagged and can be retried on the same game date.

The date selector lets you compare rankings with the previous capture. **Download shortlist JSON** exports the prospects aged 15–20 with PA of at least 145 in parts of up to 500, including display attributes and position familiarity for The Next. [Companion walkthrough](../thenext/README.md)

The Rangers baseline on **24 March 2027**, build 27.1.1+2511875, ranked 100 of 151,141 loaded men's players and 100 of 76,605 staff records. Three of the 100 ranked players also qualified among the 806 prospects, giving 903 distinct archived players. The earlier sample report assigned 152 illustrative labels under the original rules. The first scheduled capture after this baseline is 1 June 2027.

### The Next

Open **The Next** or use **View comparisons** on a snapshot. The direct link at `/#the-next` also works with FM closed. The list shows active headlines and provisional scouting notes. Choose a player to inspect resemblance, the runner-up, the biggest difference and earlier observations. Competition for the same legend can change the headline even when the player’s own score is stable. At most three players hold each headline on the same date. The strongest resemblance takes priority, followed by the lead over the runner-up and stable identity.

Each dated comparison keeps its original model and library. Open a youth observation, choose **Use this youth profile as a career legend**, then choose the position and tier. This records the manager’s designation and makes the original youth attributes available for future prospects in that career. Future season captures also retain the verified manager’s club youth and continue following previously archived prospects after age 20 while they are present in the save. [Comparison rules and tier defaults](../thenext/README.md)

## Selection

In **Tactics**, drag a player onto a position to pin them there. Picking up a player shows their current IP Meta at every destination. A move handle and the destination heading provide the same action by keyboard or tap. In **Starter and backup**, dropping on a specific row selects that depth. Rosebot recalculates the other assignments and saves the pin for this career and tactic. Choose **Automatic selection** under **Selection and availability** to release it.

The Rangers 2-2-2-1-3 opens in **Best role per player**, where teammates can share their strongest eligible slot. Saved pins take precedence. **Starter and backup** shows how Rosebot fills the formation when players compete for the same place. A third-choice prospect must also qualify for the role in which their current attributes score highest before their age and ceiling are compared.

The Rangers 2-2-2-1-3 uses the published FM27 in-possession role attribute groups and a separate world benchmark for each slot. The pitch shows outfield positional familiarity for reference. Left and right foot requirements still apply, and a goalkeeper must be natural at GK. The same role score follows the player across both phases. [Formula and research](matchlab_ratings.md)

Players confirmed away on loan stay in the club roster, contract records and match history. The current XI, cover, position candidates and third-choice prospects use players available at the club, including incoming loanees. A saved starter or backup pin for an outgoing loanee pauses until they return. In the window plan, a proposed sale of an owned player already away on loan has no effect on the current XI. Another loan-out or an attempted arrival for that player is excluded from both the squad preview and the budget.

Select a position on the squad board to compare its starter, backup and prospect in
**Role performance**. Switching phase changes the measures for the assignment. For an
advanced wing-back, compare the number of crosses attempted and completed per 90,
completion percentage and expected assists per 90. The candidate comparison shows the
same measures for every eligible player and can sort on any of them.
Open a player from recruitment or search to inspect their output for a tactical slot
and phase. A player outside your club can be compared with eligible squad players
when the club analysis and player detail share the same snapshot.

FM27 build 27.1.1+2511875 supplies individual season totals for league, domestic cup
and continental matches. A player can earn these minutes across roles and teams.
Per-90 rates use recorded minutes. Percentages use attempts as the denominator.
Zero attempts leave the percentage blank. Limited-detail competitions can leave some
measures unavailable. The positional and role-fit models still determine selection.

The squad median gives each eligible player one observation per available measure.
The default 450-minute filter is a five-match viewing preference. Change it to any
positive minutes or 900 minutes to inspect a different sample. At least three
observations are required to display a median. The count beside each median shows
how much evidence that number represents. Optional percentile columns use that same
group and minutes cutoff. Each player below the observed value counts once and each
tie counts half. A lower goals-conceded rate ranks higher. Playing style, opposition and set-piece
duties can affect each player's output. [StatsBomb full-back recruitment example](https://blogarchive.statsbomb.com/articles/soccer/using-statsbomb-iq-for-player-recruitment-full-backs/)

The match reader uses the FM27 record layout documented by FMMT 27. Its reduced-detail
check treats an outfielder with less than 8.5 recorded km per 90 in a played competition
as potentially missing detailed events. On 24 March 2027 in the Rangers career, an
independent disk read matched all 79 positive-minute players on minutes and all 1,556
available measurements across 24 metrics, including players with loan or youth minutes.
[FMMT 27’s data coverage](https://github.com/fmoreoo/FMMT-27#limits) · [fmsave season statistics](https://rhiever.github.io/fmsave/guides/what-a-save-holds.html)

Every slot in the Rangers 2-4-1-3 uses a weighted mean of its in-possession FM
role attributes. Key attributes count once, preferred attributes count half,
and other attributes carry zero weight. Position Meta has its own column.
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

In the **Transfer window plan**, compare the current and proposed starter, backup and cover for every tactical slot. The preview uses the squad board's assignment rules and the same role benchmarks. It applies proposed arrivals and departures together, identifies unresolved players and flags slots that lose cover. **Count departure proceeds and wage savings** controls the financial assumptions. An unknown fee, wage or budget can leave affordability unresolved even when the lineup can be calculated.

For a configured attribute-based role, Recruitment compares the selected starter and
backup with the players assigned to that slot at divisional rivals. A vacant place is
the first priority. The cover comparison uses the higher of the rival backup median
and 85% of the starter's score, a club preference. The larger starter or cover gap
sets the search for that slot. A candidate qualifies on a better current role score
or, for a young transfer target, a better projected score. Wage affordability requires
a recorded amount. Role gain uses the same world benchmark for reference and candidate.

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

**Clubs** lists identified clubs with retained men's players on the loaded game's
forward rosters. Choose a club to search its players by FM club ID. Median age uses
all listed players of known age. The first-team mean uses recorded CA values from
the senior roster. Known weekly wages sum listed players' observed wages before
loan cost sharing. The count shows how many players supplied a wage. A player
listed at more than one club is assigned to the club whose current playing team
also lists him. An unresolved cross-listing is omitted. A dated full scan retains
the directory offline. An older archive may cover only the managed club.
The FM27 club layout identifies the first club-vector entry as the senior team.
[FM27 club and team fields](https://github.com/barak14/fm-editor/blob/main/docs/fm27/memory-layout.md)

The only manager context is **No Marty No Party at Rangers in FM27** (club UID
1570). The API verifies the manager name, game version and club UID; there is no
career or managed-club switcher. This cannot distinguish another save with exactly
the same manager and club. Gary's Celtic (UID 1569) has a separate, read-only watch
view, squad filters and a top-11 individual Meta comparison. This does not change
Rangers tactics, decisions, recruitment budgets or saved targets.

Data-table headings sort on click or keyboard activation and toggle direction.
Unknowns stay last. Local table choices persist through filtering and reloads.
Use **Columns** above a table to show or hide fields. Choices are saved for that
table in the browser. **Restore defaults** resets the current table. The identifying
column stays visible. Hiding the sorted column preserves the order and shows its
name beside the control.
Search and staff sorting happen before pagination, including search position and
world rank. Action controls and comparison matrices are not sortable headings.

## Local player and club art

Profiles and their printable cards can display a local FM27 portrait for a
unique player UID. Rosebot checks the Windows Documents FM27 graphics folder
under `faces` and `iconfaces` for `<UID>.png` or `<UID>_face.png`. The Clubs
directory matches numeric crest filenames in `Logos TCM26` club folders,
`logos/clubs`, or the installed Genie's `gsg/Pictures/Clubs`. Crest folders are
indexed once per Rosebot process. Missing art leaves the name and controls in place.
The 2 December check verified the local Rangers (1570) and Celtic (1569) crests.
The FM27 face and TCM junctions pointed to a missing FM26 graphics directory.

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

Open a Rangers or Celtic player's development in Sessions, or expand the role history
in a player profile, to compare the same in-possession role on a fixed /100 scale.
The timeline uses the latest retained observation for that player on each game date
through the selected session or profile date. It includes earlier club refreshes.
The change is the difference from the immediately preceding date. Missing weighted
attributes leave that score and its adjacent changes blank. The club's full key
and half preferred weights are applied to both observations independently of position,
foot, or the world leader.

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
