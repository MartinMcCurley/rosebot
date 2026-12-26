# Compact desktop interface

Open `Rosebot.vbs`, `Start-Rose.bat`, or the Rosebot desktop shortcut.
The launcher starts the Python server without a console and opens Edge in app
mode with its own profile at `%LOCALAPPDATA%\Rosebot\window`. It reuses a
running Rosebot server after checking `/api/app`; another app on the port is an
error, not a reason to open the wrong page. Server logs are written to
`%LOCALAPPDATA%\Rosebot\server.log`. `ROSE_PORT` defaults to 8766, leaving
FMSuperScout on 8765. Direct `python RoseAI/ui/server.py` still opens a browser.
The local server remains available when the window closes.

Desktop workspace preferences belong to the dedicated Edge profile. Existing
preferences in a separate browser remain in that browser; they are not copied.

On launch, Rosebot reads the loaded save and opens the Rangers squad overview.
Switch the pitch between first choice, second choice and prospect, or select a
position to see all three together. Tactical Meta is the score Rosebot uses to
pick the XI. It uses the in-possession attribute profile. Familiarity for each
phase is available in position details. The club list uses each player's assigned slot, or
their best eligible slot in the tactic. A dash means no eligible slot.

Danger marks an empty senior choice or a backup below the minimum CA cover
standard. Watch marks a weakness against the division, your own XI, or a backup
with less than 85% of the starter's Tactical Meta. Select a slot for its reason.
The prospect place shows a qualifying club player aged 21 or younger. Senior
coverage is assessed independently of that development place.

Career controls live under **Club, tactic & selection settings**. The community positional model
supplies the player scores. The portrait formation follows the football viewer
in [Pablo Corso's Tactical Board](https://github.com/PabloCorso/tactical-board).

## Importing an FM staff search

In FM27, open **Recruitment → Staff Recruitment → Staff Database** and apply the filters you
want, including Staff Interest. In Rosebot, open **Staff** and press **Ctrl+L**
or click **Load FM staff list**. The directory imports the full result set,
including player-coaches. Change the FM search and repeat to replace the list.
The player import shortcut continues to work outside the Staff panel.

Billericay uses the live import. Its table, filters, CA, PA and staff attributes
use the attached save. The Club job column shows the current contract role
where available. Unverified fields are left blank. Reapply your FM filters if
you used Back to reopen a cached results screen and Rosebot asks you to refresh.
In the Rangers **Staff directory**, **Current Rangers staff** reads all squads'
current coaching, medical, recruitment and board appointments, the director of
football and the human manager from the save. Opening the directory or choosing
**Reload staff** checks current employment. **Directory source** also offers
**Dated world snapshot** and **FM Staff Recruitment**. Choosing recruitment
opens the imported list, reading it from FM on first use. **Load FM staff list**
reads the current FM results again.
The **Rangers** quick filter returns from the world snapshot to the live club.

## Rangers staff snapshot

The Rangers snapshot directory reads
`%LOCALAPPDATA%\FMSuperScout\dump.json` without changing it or invoking the
scanner. It caches by modification time and size. Reloading the staff table
notices a changed file; missing or invalid files show an actionable empty state.
No stale cache is served after a failed reload.

The staff export's game date is always visible separately from the live player
date. Ages and attributes are export values, not recalculated live facts. Wages
use the export's currency. Attributes are normalised to the exported 1–20 scale,
with missing/out-of-range values treated as unknown.
Jobs with known Dutch labels are translated; unknown job labels are retained.

The initial staff club is inferred from exported player IDs shared with the
selected live team. It is a convenience filter, not proof of save identity;
the user can choose a different club, all clubs, or unattached staff. Changes
of save/club should be accompanied by a fresh FMSuperScout export.

Validation: staff snapshot scoping, missing values, sorting, pagination and
unavailable-source tests; existing selection/tactic tests; live Rangers browser
checks at 1440×940 and 390×844. Browser plugin unavailable, so existing Python
Playwright was used. No new dependencies were installed.

## First-team coaching assignments

**Staff → Coaching assignments** opens the Rangers plan. On FM27 27.2.0 and 27.2.1,
opening the plan or pressing **Reload staff** reads the club’s coaching
department from the attached save and checks each person’s current contract.
The manager is checked through their own contract. First-team coaches enter
the plan automatically. Staff contracted to other Rangers squads appear in
**Coaching pool**, where you can include those eligible for senior training.
Saved choices apply only to people on the roster being displayed.

The plan proposes one dedicated lead per training area from the selected pool.
The 4 January 2027 assignment stars and workloads are available under
**Historical assignments and workload**. Current duty allocations and workload
can be checked on FM’s assignments screen. Live projections use the current
staff attributes available to Rosebot. A missing specialist rating leaves the
projection blank even when a coach holds that job.

With FM disconnected, **Archived coaching plan** shows its source date and
offers **Load current staff from FM**. It uses the January recording or a newer
complete Rangers staff export with a matching manager. The staff directory
continues to show the date of its own import or snapshot.

On 12 August 2027 in the Rangers save, the club coaching list contained 42
hired staff across squads, including analysts. A separate read of registered
staff contracts confirmed the four senior goalkeeping coaches and the absence
of Allan McGregor. The set-piece coach contract code also agrees with the
independent FM27 reader’s staff-job table. [FM editor’s FM27 layout notes](https://github.com/barak14/fm-editor/blob/main/docs/fm27/memory-layout.md)

The [FM27 Coach Calculator](https://fmcalc.com/) supplies the model for
single-assignment stars. Coaching descriptions are scored at both ends of their
attribute bands. A specialist's observed solo rating provides direct evidence
when newer inputs are incomplete. Goalkeeping is a single attribute in this
model. The export's legacy goalkeeper fields and People Management are never
substituted for Goalkeeping or Authority.

**Find staff for this area** opens the active staff source and sorts by the
estimated solo stars for the selected assignment. Editable minimums come from
the proposed lead’s recorded values, taking the lower bound for a descriptive
band. A vacant area starts with any recorded value for its main attribute.
The coaching search retains the current FM or file pool and displays its
date. Goalkeeping requires the single FM27 Goalkeeping field, which the
directory sources currently omit.

## Comparing staff for a role

In **Staff directory**, choose **Coaching stars** under **Table view** to see
all nine coaching assignments side by side. Click a category heading to sort
the entire selected staff list by its estimated solo stars. In other views,
open **Columns** to add individual categories.

Open **Staff directory → Role ratings** and use **Compare for**. Each candidate
is evaluated for the chosen role regardless of their current contract job.
The nine coaching assignments estimate full-time dedication to one training
area as a single-role coach. Shared time and a secondary job can lower FM’s
displayed assignment stars. Sorting and the minimum-star filter apply to the
whole selected pool before paging or exporting. A range qualifies only when
its lower end meets the minimum.

The FM27 Database calculator documents the formula for database 2700,
version 27.1.1. Each category contributes up to 60 points from the
specialist attributes. Add two thirds of the sum of Authority, Determination
and Motivating, rounded down. Every ten points adds half a star. Scores
50–59 earn 3 stars, 60–69 earn 3.5, 70–79 earn 4, 80–89 earn 4.5, and
90–100 earn 5. The nine published assignments use different specialist weights.
The two set-piece inputs are Set pieces and Tactical knowledge for hired
staff. A human manager uses Tactical for the second input. [Formula and weights](https://fm27database.wiki/guides/player-development/) · [Thresholds and workload](https://fm27database.wiki/tools/coach-calculator/)

The live directory and FM recruitment lists read Authority directly on its
1–20 scale. In the Rangers save on 12 August 2027, Craig McPherson read 10
and Barry Lewtas read 16, consistent with their recorded Average and Very Good
profile bands. Club job labels use the employing team's classification and age
limit. The Rangers read confirmed first team, U21, U19 and U18 contracts.
[FM27 staff and team layout](https://github.com/Jackhamerp24/Football-Manager-27-Editor/blob/main/offsets/layouts/windows.json) · [Independent squad checks](https://github.com/Jackhamerp24/Football-Manager-27-Editor/blob/main/tests/Fm27Editor.Core.Tests/StaffTeamTests.cs)

The dated world export lacks Authority and squad level. Both staff sources
omit the unified Goalkeeping attribute. Rosebot calculates both ends of an unknown Authority
using 1 and 20. Missing specialist inputs such as Goalkeeping leave the result
blank. Open a candidate and enter the exact value or descriptive band from
their FM profile for a temporary preview. These entries last for that dialog.

Two Rangers solo assignments recorded on 4 January 2027 also have profile
bands for all required inputs. Craig McPherson’s bands give 61–69 points in
Defending Tactical, or 3.5 stars throughout, matching FM’s recorded 3.5.
Rodger McLennan’s bands give 26–35 in Possession Technical, or 1.5–2 stars,
including FM’s recorded 2. These observations cover two assignments. The
automated numeric reference uses the published FM27 Mikel Arteta profile,
including his 79 in Attacking Tactical and 85 in Possession Tactical. [Published profile](https://fm27database.wiki/staff/mikel-arteta/)

For ten backroom jobs, the adjacent columns show the relevant FM27 profile
attributes. **Key average /20** is Rosebot’s equal-weight comparison and
requires every listed input. Genie Scout documents a separate rating per job.
Its public feature description gives no coefficients or job-star thresholds.
[Observed FM27 highlights](https://github.com/jamiebolden/fm-scoring/blob/main/weights/fm27_staff.md) · [FM Workbench role reference](https://www.fmworkbench.com/fm27-hoyd-youth-intake-scouting-guide) · [Genie Scout staff features](https://geniescout.com/features/)
