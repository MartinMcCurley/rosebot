# Compact filters

Squad, Tactics, Recruitment, Shortlist, Sessions, Celtic and Staff keep independent
filter state and named presets. Filters sit beside the table they affect. Clubs and
Snapshots use shorter toolbars above the results. Player search has its own saved-search library.
Presets and filter state live in browser storage; the desktop app has its own
browser profile. Clear filters removes the active conditions without deleting
saved presets. A repeated preset name updates that preset.

Ordinary filters intersect. The player pitch permits multiple positions
(OR within that group), using familiarity 15+ for outfield players and 20 for goalkeepers. Search selects one position because
its rating and similarity are evaluated at that position. Active filters appear
as individually removable tags. Unknown numbers do not pass an active range.

In Player Search, **Filter groups** combines groups with **All** or **Any**.
Within each group choose **All conditions**, **Any condition** or **At least**
and enter the number of matches. A range includes both endpoints. Each
attribute or player field counts once per group. A missing value earns no
match for that condition. The result also has to pass the ordinary filters.

For example, pick the **Deep-Lying Forward** role template and a minimum
of 14, then **Add key attributes**. This starts at five matches from the six
club-designated DLF keys. Both the threshold and required count are editable
scouting preferences. Up to eight groups and 48 conditions fit in one search.

Use **Sort** to order the matching players by up to three fields. For example,
sort by descending Role Meta, ascending wage and ascending age. Shift-click
a heading to add it to the order or reverse its direction. A normal click
sorts by that field alone. Missing values come last within each tie. The same
order applies before pagination and shortlist export. Named searches retain
their filter groups and sort order.

**Scout by match output** opens a separate table for a tactical slot. Choose
the managed club, a club opened from the directory, or the imported FM player
list. Only role-eligible players contribute. Pick a measure, a minimum number
of minutes and, optionally, a minimum percentile. The denominator beside the
table counts players who meet the minutes floor and have an observed value for
that measure. Ties use their midrank. At least three observations are needed
for a percentile. Lower goals conceded per 90 earns a higher percentile.

The table reads season totals only when you choose **Load match output**,
for up to 500 eligible players. A saved scan can supply its recorded managed
club totals. Scans without matching-date totals display their availability.
The 450-minute default is a club viewing preference. Season minutes can span
clubs and roles. The scope, units, missing-data checks and independent FM27
reader comparison are documented in [Role performance](workspace.md#selection).

| View | Filter scope |
|---|---|
| Squad roster | Players from the analysed club. Club team, depth chart and loan status can be combined with position, age, ability, wage and contract filters. |
| Search | Full retained player database before pagination. Choose a tactic slot or best eligible role and apply current or potential Role Meta ranges alongside position, attribute and financial filters. |
| Staff | Full independently dated staff export before pagination; name/club, job, age, CA/PA, wages, nationality, contracts and all 23 staff attributes |
| Analysis | Filtered squad summary; each player counted once at highest familiarity. Full-club budget and selection overview remains explicitly labelled |
| Tactics | Candidate table by name, position, age, quality, fit and slot; the complete formation and saved selection decisions remain visible |
| Recruitment | Recommended transfers/loans, by name/club, slot, move, fit, fee and wage. Shared transfer-plan totals still include every planned move |
| Shortlist | Select a named watchlist or all saved targets, then filter by slot or Role Meta. A target may belong to several lists and carry one short scout note. The selected slot also focuses the comparison. |
| Sessions | Development results for the selected population and session, by name or club and tracking status. |
| Clubs | Club name or FM ID, minimum listed players, minimum mean first-team CA and recorded transfer budget. |
| Snapshots | Search the selected player or staff ranking by name or club. Staff searches also match the recorded job. |
| The Next | Prospects in the selected snapshot, by player, club, legend or comparison status. The chosen order applies before pagination. |
| Celtic | Players on the Celtic roster. The club summary covers the full squad. |

**Age 21 or younger** includes 21-year-olds. **Age ≤21 · PA ≥140** adds the displayed PA threshold.
Expiring contracts run from the relevant data date through the next 365 days.
Staff uses its export date, not the later live player date. My club for staff
requires a club inferred from shared player IDs; it does not silently broaden to
all staff when that mapping is unavailable.

The Rangers 2-4-1-3 ranks eligible players using their FM role attributes.
Community positional Meta supplies an independent position rating. Historical
model preferences are migrated. No transfer-interest, transfer-list, gender,
competition or agreement filters are invented where the data has not been
verified. Staff records are explicitly a snapshot, not live staff memory.

Validation: unit checks cover compound predicates, unknown values, position OR,
date windows, backend bounds and pre-pagination staff filtering. Rendered checks
cover all tabs, preset save/load/clear, empty results, pagination reset, player
profiles, independent filter scope, and desktop/mobile layout.
