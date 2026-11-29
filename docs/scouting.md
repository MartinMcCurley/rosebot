# Scouting milestone

The Genie Scout inventory is the feature backlog, not a claim of complete parity.
Rosebot keeps its existing read-only, build-checked FM26/FM27 connector. This
milestone improves the browser over the population it already reads.

## Available now

- Every retained men's player is searchable, even with an unknown date of birth,
  unranked attributes, or an age outside the recruitment model's 14–45 range.
- Combined age, CA, PA, PA-minus-CA, current Meta, Potential Meta, fee and weekly wage ranges;
  club substring, established position (15+ familiarity), contract status and
  expiry-date filters. All active conditions must match.
- Any visible attribute, foot ability or hidden trait can have a displayed
  1–20 minimum and maximum. Missing/invalid raw values fail active conditions.
- Up to 12 selected attribute columns, sorting in either direction with unknowns
  last, and 100-player pages with a match count against the loaded population.
- Saved searches, including selected columns and sort, stored in browser local
  storage under the existing career/build/club scope. A repeated name updates
  that saved search. The last successful search is restored within that scope.
- An under-19 preset: age at most 18, PA at least 160, professionalism at least
  15, stored fee at most £3m. This does not imply projected striker suitability.
- **Find similar** in any player profile opens the player browser, clears prior
  conditions, selects the reference's best natural/established Meta position,
  and ranks matching candidates. Other filters can then narrow replacements.

community positional Meta ratings, club analysis, shortlist and player comparison workflows are
available. No new memory offsets or game writes are introduced.
Position scores are cached within a reader snapshot and invalidated when the
population or snapshot timestamp changes after Attach or Update.

Search shows **Value** and **Asking price** by default. Both headers sort the
whole matching population before pagination, with unknowns last in either direction.
Value is the stored transfer value in GBP. Asking price stays blank in Search
and on the profile whenever a club-set amount cannot be verified. This includes
unattached players, who have no selling club. The Unattached filter and club
label require both the team and the employment contract to be absent.

In FM27 27.1.1, Hereford's transfer-listed Aaron Skinner had a stored value of
£13,662. Recruitment displayed £13,750 and the profile displayed £14K.
The candidate signed player field at +568 was unset for Skinner and across
the scanned save. The installed build also distinguishes calculated asking
prices by interested club. Neither field establishes a guaranteed accepted bid.

Player names open profiles from results, rank comparisons and top tens, saved
targets, comparison headings, transfer plans, recommendations, tactic candidates,
and depth charts. Pitch backups and prospects open their own profiles. Saved
links resolve their stable identity after reload; ambiguous identities and UIDs
are rejected. Session names open development; the name there opens the current
player. Experiment names open their frozen player inputs rather than a live record.

## Exact values and estimates

CA, PA, contract information and attributes come from the existing reader.
PA minus CA is remaining capacity, not a prediction of development. A zero
stored price at a club is unknown; an unattached player's transfer fee is zero.
Current wages do not predict the contract a player will demand. Affordability
and similarity do not establish willingness to join.

Similarity is a Rosebot estimate, **not Genie's algorithm**. It uses the positive
community positional Meta coefficients for the selected position, excluding hidden traits and
feet from the attribute component. Raw 1–100 differences are divided by 99.
The weighted RMS distance doubles squared penalties for attribute shortfalls.
The final score is `max(0, 100 × (1 − .70 × attribute_distance − .15 ×
weaker_foot_distance − .15 × familiarity_distance))`; foot distance uses the
lower foot value, and familiarity distance is divided by 19. Only candidates
with familiarity 15+ and complete required data are ranked. The reference is
excluded. A 100 means equal measured inputs, and stronger players can score
below 100 because this measures resemblance. Three weighted attribute shortfalls
are displayed. Reference lookup uses the existing stable player identity rather
than a memory address, and reports a missing reference after changing saves.

## Recruitment workbench expansion

The current leader at each position in the loaded save scores 99. Search uses that
same full-save benchmark after filtering by club, importing an FM list or paging
through matches. Potential Meta can exceed 99. Legacy saved searches are migrated away
from custom/role rating settings. The historical calculation API is retained
for reproducibility, but those models are not selectable in the app.

Estimated commitment is stored fee plus `52 × weekly wage × wage multiplier ×
years`, plus an entered allowance for fees and bonuses. The horizon is 1–5 years;
the wage multiplier is 0.1–5. The allowance is applied to each candidate, not
read from his contract. A maximum commitment filters this total; it is not an
automatic affordability check against club finances. Unknown costs remain
unknown. The existing shared transfer-window plan is still where multiple
moves are assessed together against the club budget.

Recruitment score is a preference model on a 0–100 scale:

- 40% current quality from the underlying attribute index at the selected position, or the best eligible position on that underlying scale.
- 20% potential capacity: PA/2, not projected development.
- 15% age preference: 100 at 18 or younger, decreasing by five per year.
- 25% cost efficiency: `100 / (1 + commitment / cost_benchmark)`.

The default benchmark is £10m and is editable. Unknown components prevent an
overall score. Each result exposes its component scores and weighted points.
Quick lists reset filters: Top players sorts CA; Most promising uses age ≤21,
PA ≥140 and sorts PA; Bargains uses CA ≥100, commitment ≤£10m and recruitment
score. These are starting points, not calibrated league readiness or interest.

Search rows now save targets and add players to comparison directly. Comparisons
include snapshot dates, ages, a three-year cost at current wage, and attribute
deltas against the first player. Green favours higher attributes except injury
proneness, dirtiness and controversy, where lower is preferred. Tactical context
can change which attributes matter; this is not an automatic overall winner.

After applying player filters in **Search**, click **Export all to shortlist** to save
every matching FM27 player across all pages. In Football Manager, open **Shortlists**
and load the named `.fmf` from the FM27 shortlists folder in Documents. The export
includes each FM UID once. Repeated exports get separate filenames.

Saved targets on Rosebot's **Shortlist** tab can also be exported and imported as versioned **Rosebot JSON snapshots**.
This is not Football Manager `.fmf` interchange. Imports are limited to 500
players and 2 MB, validate all records before merging, and preserve existing
targets on identity collisions. Imported addresses and tactical selection scores
are discarded. Refresh a profile to resolve its stable identity in the current
save and obtain current facts. The user-selected career scope receives imports;
cross-career snapshots do not establish that a newgen is the same person.

Backend tests: `python -m unittest discover -s agent -p 'test_*.py'`.
Portable shortlist and comparison checks: `node agent/test_shortlist.cjs`.

## Remaining parity work

The next foundations need verified data before exposing controls: nationality
resolution in the live reader, named competitions, newgen flags, clauses,
traits, injuries, transfer interest, staff and club facilities. Offset research
alone is not a completed user-facing feature.

Role-specific potential search, calibrated development probabilities and rates,
cross-career statistics, scheduled snapshots, importing FM shortlists into Rosebot,
overlays remain future milestones. Existing heuristic
projections and manual snapshots are not substitutes for those capabilities.

## Verification

`python -m unittest discover -s agent -p 'test_*.py'` includes search regression
coverage for complete population visibility, intersecting constraints, unknown
costs, contract dates, duplicate UIDs, paging, attribute scaling, malformed
requests, similarity penalties and stable reference lookup after reload.

`GET /api/players` accepts scalar filters plus JSON `attributes` such as
`{"Professionalism":{"min":15},"InjuryProneness":{"max":8}}`, comma-separated
`columns`, `sort`, `direction`, `limit` (1–200), `offset`, and a stable player key
in `similar`. Validation errors return HTTP 400 rather than silently ignoring
bad criteria. Profile and search attribute values use the same display scale.
