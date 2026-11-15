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

Players is the initial view. The compact interface uses slate surfaces and teal
controls, striped tables, a filter sidebar, and separate Tactics, Staff, Search,
Analysis, Recruitment, Shortlist and Changes views. Existing theme preferences
are respected; new profiles default to dark. Career controls and the fixed Match Lab 13b model label
are under **Club, tactic & selection settings**. Match Lab 13b is the sole active
player scoring and selection model.

## Staff source

Rosebot does not yet have verified staff-memory offsets. `/api/staff` reads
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
