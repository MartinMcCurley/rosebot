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

In FM27, open **Recruitment → Staff Recruitment** and apply the filters you
want, including Staff Interest. In Rosebot, open **Staff** and press **Ctrl+L**
or click **Load FM staff list**. The directory imports the full result set,
including player-coaches. Change the FM search and repeat to replace the list.
The player import shortcut continues to work outside the Staff panel.

Billericay uses the live import. Its table, filters, CA, PA and staff attributes
use the attached save. The Club job column shows the current contract role
where available. Unverified fields are left blank. Reapply your FM filters if
you used Back to reopen a cached results screen and Rosebot asks you to refresh.
Rangers also offers the dated directory through **Show staff snapshot**.

## Rangers staff snapshot

The Rangers snapshot directory reads
`%LOCALAPPDATA%\FMSuperScout\dump.json` without changing it or invoking the
scanner. It caches by modification time and size. Reloading the staff table
notices a changed file; missing or invalid files show an actionable empty state.
No stale cache is served after a failed reload.

The staff export's game date is always visible separately from the live player
date. Ages and attributes are export values, not recalculated live facts. Wages
use the export's currency. Attributes are normalised to the exported 1–20 scale,
with missing/out-of-range values treated as unknown. Role-specific table views
and attribute thresholds help compare people without inventing coaching stars.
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

**Staff → Coaching assignments** opens the Rangers plan. The recorded matrix
comes from the FM assignments screen on 4 January 2027 and includes the four
U21 coaches eligible for first-team training. Selecting a training area shows
its current coaches, its proposed dedicated lead, the duties to remove and the
attribute weights. The coaching pool can be adjusted locally as staff change.
The staff directory remains available in the same tab.

The dated recording in `RoseAI/ui/rangers_coaching.json` supplies the observed
assignments, restrictions, workloads and profile descriptions. A matching FM27
staff export can supply further attributes and club coaches. Reload staff
rereads that export. The recorded matrix retains its capture date. Additional
staff require a selection in the coaching pool because the export omits squad
level. Each coach can lead one area in the suggested plan. Supporting coaches
and final workload are decisions to check in FM.

The [FM27 Coach Calculator](https://fmcalc.com/) supplies the model for
single-assignment stars. Coaching descriptions are scored at both ends of their
attribute bands. A specialist's observed solo rating provides direct evidence
when newer inputs are incomplete. Goalkeeping is a single attribute in this
model. The export's legacy goalkeeper fields and People Management are never
substituted for Goalkeeping or Authority.
