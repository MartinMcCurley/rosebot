# Scouting milestone

The Genie Scout inventory is the feature backlog, not a claim of complete parity.
Rosebot keeps its existing read-only, build-checked FM26/FM27 connector. This
milestone improves the browser over the population it already reads.

## Available now

- **Player details** filters primary nationality by its three-letter FM code, stronger foot, height in centimetres and current, home or world reputation. Equal feet means both raw foot abilities are identical. Reputation uses FM's recorded 1–10,000 values. **Club & availability** can filter the managed club's incoming or outgoing loans when its forward roster and employment records identify them. These fields can also be sorted or exported in the column picker. [Player data mapping](memory_mapping_player_attributes.md) · [FM27 reputation validation](fm27_upgrade.md)
- When Football Manager is closed, **Search**, **Clubs**, player profiles and **Shortlist** comparisons can read the career's dated last scan. Rosebot archives a completed full read after analysing the managed club. New archives retain the player population, tactical roles, club rosters where available and the club's recorded match output. The earlier Rangers validation scan covers 158,897 players on 4 January 2027 and its own club membership. Its primary nationality codes, loan directions and season output were never captured. Billericay uses its own archive.
- Every retained men's player is searchable, even with an unknown date of birth,
  unranked attributes, or an age outside the recruitment model's 14–45 range.
- Combined age, CA, PA, PA-minus-CA, current Meta, Potential Meta, fee and weekly wage ranges;
  club substring, established position (15+ familiarity), contract status and
  expiry-date filters. All active conditions must match.
- Any visible attribute, foot ability or hidden trait can have a displayed
  1–20 minimum and maximum. Missing/invalid raw values fail active conditions.
- Open **Columns** above Player Search results to choose ratings, contract fields,
  recruitment costs and up to 12 attributes. Player names stay visible. Search
  remembers the selection for this career. Named searches also save their layout.
  Sorting applies to all matches across 100-player pages, with unknowns last.
  Hiding the sorted column keeps the order and shows the active sort above the table.
- Player Search defaults to **Position Meta**, with **Role Meta** and **Potential Role Meta**
  alongside it when a tactic is loaded. For a specific slot, the positional score uses
  its in-possession position. Equal positional scores are ordered by Role Meta when
  no other tie-break is selected. Choose a tactical slot to filter for eligible
  players, sort by either role score, or set a score range. Best role uses
  the highest current score across eligible slots and projects that same slot.
  The benchmark is the eligible world leader for the slot in the loaded save,
  even when the pool is a shortlist or an imported FM list.
- **Search players for this role** in a slot’s candidate list opens the full
  player database ranked for that slot. Opening a result takes you to the same
  role in the player profile. Shortlist comparisons use the chosen slot for
  every player and explain eligibility from their saved attributes.
- Saved searches, including selected columns and sort, stored in browser local
  storage under the existing career/build/club scope. A repeated name updates
  that saved search. The last successful search is restored within that scope.
- **Export CSV** downloads all matching rows in the current sort order, using the visible
  columns in their chosen order. Unknown values are blank and recorded zeros remain numeric.
  **Tactical slot** and **Role** can be included beside their ratings. Live and saved
  searches both export from the displayed snapshot.
- An under-19 preset: age at most 18, PA at least 160, professionalism at least
  15, stored fee at most £3m. This does not imply projected striker suitability.
- **Find similar** in any player profile opens the player browser, clears prior
  conditions, selects the reference's best natural/established Meta position,
  and ranks matching candidates. Other filters can then narrow replacements.
- **Find role replacements** uses the selected tactical slot and the player's stable identity.
  Search also lets you compare with the starter or backup. **Role gain** is the difference
  in current Role Meta on the same saved-world benchmark. **Role similarity** uses weighted
  root-mean-square distance across all current role weights, including the research adjustments. It scores an
  exact match at 100 and the largest possible difference at zero. Match eligibility and
  costs are assessed separately. Opening this search retains financial limits and the
  active FM result pool.

Position scores are cached within a reader snapshot and invalidated when the
population or snapshot timestamp changes after Attach or Update.

Search shows **Value** by default. **Asking price** is available under Columns. Both headers sort the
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

In the Rangers save on 24 March 2027 (FM27 27.1.1+2511875, 151,141 players),
Youssef Chermiti scored 73.3 at left Deep-Lying Forward, with 78.4 projected.
Search, his profile, Saved targets and Compare returned the same ratings.
His Position Meta was 80.1. All eleven selected players’ current slot scores
matched their Search results at full precision.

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
The positional similarity score is `max(0, 100 × (1 − .70 × attribute_distance − .15 ×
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
through matches. Potential Meta can exceed 99. The current tactic supplies
the in-possession role and determines which players are eligible for the slot.
The Rangers 2-4-1-3 uses the club’s role-attribute weights of 1 for each key
attribute, 0.5 for each preferred-only attribute and 0 for all others.
A player who has the same weighted attributes gets the same unscaled role
score regardless of foot or familiarity. The scoring
method, empirical results and limitations are in [Match Lab ratings](matchlab_ratings.md).
**Projected role attributes** on the player profile shows the inputs used for
Potential Role Meta on the same unrounded /20 scale as the current inputs,
displayed to one decimal. The existing age/CA/PA estimate supplies the growth.
An incomplete attribute set produces no projection.
Legacy custom scout ratings remain available through the historical calculation API.

Estimated commitment is stored fee plus `52 × weekly wage × wage multiplier ×
years`, plus an entered allowance for fees and bonuses. The horizon is 1–5 years;
the wage multiplier is 0.1–5. The allowance is applied to each candidate, not
read from his contract. A maximum commitment filters this total; it is not an
automatic affordability check against club finances. Unknown costs remain
unknown. The existing shared transfer-window plan is still where multiple
moves are assessed together against the club budget.

Recruitment score is a preference model on a 0–100 scale:

- 40% current quality from the selected tactical role's weighted attributes. General
  searches use the selected position or the best eligible position on the underlying scale.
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

With FM closed, **Open .fmf** matches a saved FM27 player shortlist against the dated scan for this career. It reports missing, ambiguous and repeated IDs. Apply filters, open profiles, export CSV or create another FM shortlist from the matched pool. Offline exports include the club and scan date in the filename. Players with IDs shared by multiple records in that scan are omitted. **Load FM list (Ctrl+L)** reads the current in-game Player Database screen and requires FM to be open.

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

The next foundations need verified data before exposing controls: secondary nationalities,
named competitions, newgen flags, clauses,
traits, injuries, transfer interest, staff and club facilities. Offset research
alone is not a completed user-facing feature.

Calibrated development probabilities, cross-career performance statistics and overlays remain future milestones.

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
