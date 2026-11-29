# Compact filters

Every workspace tab has a compact filter rail, with collapsible groups. Players,
Analysis, Tactics, Recruitment, Shortlist, Changes and Staff use independent
filter state and named presets. Search retains its existing saved-search library.
Presets and filter state live in browser storage; the desktop app has its own
browser profile. Clear filters removes the active conditions without deleting
saved presets. A repeated preset name updates that preset.

All active conditions intersect. The player pitch permits multiple positions
(OR within that group), using familiarity 15+. Search selects one position because
its rating and similarity are evaluated at that position. Active filters appear
as individually removable tags. Unknown numbers do not pass an active range.

| View | Filter scope |
|---|---|
| Players | All players from the analysed club; position, age, CA/PA, Match Lab, development headroom, wages, contracts and selection group |
| Search | Full retained player database, before pagination; existing attribute bounds, fees, wages, contracts, costs and saved searches |
| Staff | Full independently dated staff export before pagination; name/club, job, age, CA/PA, wages, nationality, contracts and all 23 staff attributes |
| Analysis | Filtered squad summary; each player counted once at highest familiarity. Full-club budget and selection overview remains explicitly labelled |
| Tactics | Candidate table by name, position, age, quality, fit and slot; the complete formation and saved selection decisions remain visible |
| Recruitment | Recommended transfers/loans, by name/club, slot, move, fit, fee and wage. Shared transfer-plan totals still include every planned move |
| Shortlist | Saved target snapshots; the comparison selection and export remain complete |
| Changes | Player change entries by name and change type; snapshot history remains complete |

Under 21 means age at most 21. High potential adds PA at least 140 and age at most
21; these are transparent quick filters, not a claim to detect FM wonderkid status.
Expiring contracts run from the relevant data date through the next 365 days.
Staff uses its export date, not the later live player date. My club for staff
requires a club inferred from shared player IDs; it does not silently broaden to
all staff when that mapping is unavailable.

Community positional Meta is the only active player rating and selection model. Historical
model preferences are migrated. No transfer-interest, transfer-list, gender,
competition or agreement filters are invented where the data has not been
verified. Staff records are explicitly a snapshot, not live staff memory.

Validation: unit checks cover compound predicates, unknown values, position OR,
date windows, backend bounds and pre-pagination staff filtering. Rendered checks
cover all tabs, preset save/load/clear, empty results, pagination reset, player
profiles, independent filter scope, and desktop/mobile layout.
