# FM27 compatibility and research

## FM27 27.2.1+2536568 · 15 December 2026

The running Windows Steam game reported PE timestamp `0x6b1bd38e` and image
size `0x188ff000`. The read-only probe now checks all the record types used
by the profiles. These were the observed tables in `game_plugin.dll`.

| Record | Vtable RVA | Subobject offset in bytes |
|---|---|---|
| Player | `0x4ee6638` | 0 |
| Player person | `0x4ee6b68` | 648 |
| Human manager | `0x4e7cfe8` | 1088 |
| Tactics array | `0x4f754e8` | 0 |
| Player/coach | `0x5142848` | 0 |
| Staff person | `0x4f49ea8` | 256 |
| Player/coach person | `0x5142d78` | 896 |
| Recruitment search | `0x5093f78` | 0 |
| Full club finances | `0x4eafaf8` | 0 |

The Rangers save displayed 12 August 2027. The unique calendar match was
`0x07eb14e0` at RVA `0x5884560` in writable, non-executable `.srdata`.
The profile remains experimental. Only one live date was observed and the
next-day check uses synthetic data. The save was left on the same day.
The local probe report is in `.rosebot/build-probe-2721-2027-08-12.json`.

All 153,181 named players, including 12,684 player/coaches, matched the
27.2.0 archive for the same date by UID and birth date. Names, CA, PA, raw
attributes, positions, height, wages, expiry and player/coach status agreed
across the two reads. This checks continuity with the earlier reader. Hidden
values were not independently verified in an editor. Refresh lost zero records.
The senior list held 53 players and the union of Rangers lists held 105.
Saved tactic arrays were readable and competitive totals passed the existing
checks for five players in that union. The Player Database import matched
all 2,867 filtered results. Abdelhalim Abbas and Azeem Abdulai matched FM
on age, club and weekly wage.

The club directory verified 88 staff contracts across all squads, including
the human manager. The 55 senior records comprised the 20 coaching, 21
recruitment and 11 medical staff on FM's overview plus three board members.
Eric Abidal and Kevin Bain matched FM on age, role, displayed wage and contract
expiry. The coaching roster returned 41 people across all squads, of whom 29
qualified for the coaching plan. The world read found 109,406 staff records.
Rosebot imported all 21,078 results from the Staff Database search, matching
FM's total despite its 10,000-row display limit. Simen Aasmundstad appeared
as a coach at KFUM Oslo in FM and at the abbreviated KFUM O in Rosebot.

Rangers' bank balance (GBP 2,399,365), transfer budget (GBP 1,842,582),
weekly wage ceiling (GBP 1,179,214) and committed wages (GBP 1,076,558)
matched the same-date archive. Both exact wage figures also matched the
Wages tile in FM's Wage Budget screen. Rosebot subtracts them to get GBP
102,656 per week in headroom. FM's abbreviated Available Budget reads GBP 105K.

## FM27 27.2.0+2531741 · 9 December 2026

The running Steam build reports PE timestamp `0x6b132166` and image size
`0x17fcc000`. Read-only RTTI discovery returned player RVA `0x4ee5638`,
manager RVA `0x4e7bfe8`, and tactics RVA `0x4f744e8`, with their expected
subobject offsets. The player/person table is `0x4ee5b68`. Rosebot attached
to the loaded Rangers save at 10 August 2027 and retained 153,187 named player
records. Tom Rothe's displayed date of birth, contract wage and expiry, position
ratings, and technical, mental and physical attributes matched the live player
screen. Rangers' senior list contained 52 players and its combined club lists
contained 105. The finance reader returned GBP 1,842,582 transfer budget,
GBP 1,179,214 weekly wage ceiling, GBP 1,076,558 committed wages and
GBP 2,611,447 bank balance. The live calendar read matched the displayed date.
Refresh completed with no lost records, and the staff reader returned 109,434
records. Competitive season totals returned records for five players on this
save. The clock was checked at one live date only, so day rollover on 27.2.0
remains unverified. The new profile is experimental pending that check.
After restarting the Rangers Rosebot server on port 8766, the normal attach
loaded all 153,187 players and refresh completed with zero lost records.

## FM27 27.1.1+2511875 · 24 November 2026

The installed and running Steam game reported PE timestamp `0x6aff57a2` and
image size `0x1849a000`. All three RTTI checks matched the 27.1.0 profile.
The existing clock returned 1 June 2027, matching the visible Billericay Town
save. Attach validated the population and retained 144,106 men's records.
The managed club UID was 4002011. Switching between phases on the squad board
retained each slot's two ranked choices. The screenshot supplies the position
and role in each phase. The live squad supplies the players.
Live calendar rollover on this patch remains unverified.

### Roster membership

The team pointer on a player record can survive outside the team's squad list.
In Billericay's 1 June 2027 save, 29 records pointed at the first team. Its
forward roster contained 12 players, matching the senior count displayed in FM.
The other two Billericay lists contained eight players and one player.
Titus Hill-Seekings had a first-team pointer, no contract and no roster entry.

On this build, club +24 holds the vector of teams and team +56 holds the
vector of player addresses. Rosebot reads both on attach and refresh. The
Billericay selection pool is the union of the club's lists, including its
younger players. Across 29,659 team lists in this save, 21 team-linked men's
records had no roster entry or contract, including the 17 extra Billericay
records. Some players appear in multiple lists, so the reader checks all
lists before excluding an unlisted, contractless record. A free agent needs
no team listing. A player with a contract stays in world search and still
needs a roster entry to qualify for this club's selection.

## 22 November 2026: 27.1.0+2505117 experimental support

The desktop probe and installed PE both identify fingerprint
`(0x6af5c68f, 0x18878000)`. RTTI moved to player RVA `0x4e893d8`
(offset 0), human manager RVA `0x4e21778` (offset 1088), and tactics
RVA `0x4f199c8` (offset 0). These addresses alone do not validate field layouts.
The live diagnostic retained 159,683 men's player records, 82 associated with
Rangers, with no invalid CA/PA. Every one of the 107 players tracked in the
spreadsheet matched the previous 10 October capture for CA, PA, raw attributes,
positions, DOB and wages. Four non-contract players had changed heights;
those heights are not exported to the sheet. Finance reads are consistent with
the earlier capture (zero transfer budget; wage ceiling 561,985).

Clock RVA `0x58268e0` contained `0x07ea4b1b`, matching the user's displayed
10 October 2026. It is the only matching candidate in writable, non-executable
data (`.bss`). The other three date-shaped candidates were executable `.tls`
bytes and were excluded. This supports an experimental profile, following the
same limited-validation approach as 2503222. A live day transition has **not**
been checked; automated next-day tests verify decoding only, not live movement.
Do not describe this as fully validated production support.

Run `python agent/validate_fm27_2710.py --date YYYY-MM-DD` on the desktop,
using the date actually displayed in FM and keeping the save paused. This
isolated diagnostic requires a unique writable, non-executable calendar
candidate, checks RTTI and the Rangers manager/club, and saves a dated validation
report and player snapshot in `.rosebot`. It does not register a build profile,
write to FM, or advance the save. Compare reported fields with FM and verify
the same calendar address on a second date before promoting the experimental
profile to fully validated support. The diagnostic never modifies profile registration.

## 12 November 2026: corrected Rangers phase configuration

The user's screenshot and clarification supersede the earlier same-position
preset: in possession remains 3-2-1-3-1; out of possession is 5-1-2-2.
The central AMC (SS) moves to the right striker spot (TCF), while the left and
right AMCs (CHM) drop to left and right central midfield (CM). The original
striker (CFD) occupies the left striker spot. Both wing-backs become full-backs
(PFB), the DLP stays at DM, and the three centre-backs stay central. Goalkeeper
labels are BGK in possession and SK out of possession.

`tactics/fm27_rangers.json` now records these position transitions, coordinates
and labels. The configured transitions are AMC/MC for the outer AM slots,
AMC/ST for the central slot, and WBL/DL and WBR/DR for the wide defenders.
Role labels describe the screenshot; they do not add FM role-specific weights
to Meta. This is user-supplied configuration, not active tactic decoding.

## 12 November 2026: 27.0.1+2503222

Added an experimental profile for fingerprint `(0x6af38e5c, 0x185fa000)`.
RTTI discovery returned the same player, manager and tactics RVAs and subobject
offsets as 2494687. Unknown fingerprints and mismatched RTTI remain rejected.

The existing calendar RVA `0x57ca3b8` contains `0x07ea5906`, matching the live
screen's **19 September 2026**. It is the only aligned date match in the image
and lies in writable, non-executable `.xcode` (flags `0xc0000040`). This build
was checked on one date only; no save advancement was performed. The address
is unchanged from the prior build, but a live day transition on this build
remains unverified.

The candidate scan retained 158,459 men's players, all named and with valid
CA/PA ranges, including 78 Rangers-affiliated players. Emmanuel Fernandez's
visible technical, mental and physical attributes, DOB, position, height, wage
and contract expiry matched the game. Pandur's squad wage and expiry matched.
Hidden attributes and CA/PA remain range-checked rather than editor-verified.
Rangers' transfer budget is zero, wage ceiling 561,985 and committed wages
625,455/week, agreeing with the portal's zero transfer budget, 625k spending
and 63k deficit. Rosebot currently clamps wage headroom to zero.

This save has two employed human managers. Set `ROSE_MANAGER_NAME` to
`No Marty No Party McCurley` to select Rangers explicitly.
Evidence: `.rosebot/build-probe-2026-11-12-clock.json` and
`.rosebot/patch-validation-2026-11-12.json`. The latter used the previous
profile's fields in an isolated diagnostic; its build label names that candidate.

## 11 November 2026: 27.0.1+2494687

Added a separate fingerprint-gated experimental profile; retained 27.0.0 and
FM26 support. Unknown fingerprints and mismatched RTTI still fail closed.

- Fingerprint: PE `0x6ae8b5a4`, image size `0x17cb9000`.
- Vtable RVAs: ACTUAL_PLAYER `0x4e2b4e8` (offset 0), HUMAN_NON_PLAYER
  `0x4dc4938` (offset 1088), TACTICS_CREATOR_ARRAY `0x4ebd5f8` (offset 0).
- Calendar RVA `0x57ca3b8`: `0x07ea1afa`, matching **7 September 2026**
  in FM. It resides in writable non-executable `.xpdata` (flags `0xc0000040`).
  The other date-shaped match, `0xd56590`, is executable code and was rejected.
  The new address has been checked on this live date, not yet across live day
  transitions; synthetic day-transition and invalid-clock tests remain in place.
- Read 61,239 player records and 72 records affiliated with Rangers' teams.
  Human manager: No Marty No Party McCurley. The current club short name is
  `Ranger`; club UID scoping remains authoritative.
- Existing player, position, name, DOB, contract and finance offsets remain
  valid. Emmanuel Fernandez and Ivor Pandur's visible attribute panels, height,
  DOB, wage and expiry matched. Fernandez: 194 cm, 20 November 2001,
  GBP 6,000/week through 31 May 2029. Pandur: 187 cm, 25 March 2000,
  GBP 20,000/week through 31 May 2030. Hidden attributes and CA/PA were not
  independently verified against an editor.
- Budgets: transfer GBP 2,000,000; wage ceiling 564,947; committed 550,991;
  headroom 13,956/week. The portal displays GBP 2m, 550k and 14k respectively.
- Two non-Rangers records contain unresolved PA sentinels above 200; these
  are not meaningful potential ratings and must not be published as numeric PA.
- Rangers' explicit preset is now the user's **3 CB, 2 WB, 1 DM, 3 central AM,
  1 ST**, with GK. Both phases use the same positions; this is configuration,
  not automatic live tactic/role decoding. Injuries and loans still need review
  in FM when using attribute rankings for selection.

Read-only diagnostic evidence is saved in `.rosebot/build-probe-2026-11-11-clock.json`
and `.rosebot/patch-validation.json`. `agent/validate_fm27_patch.py` reproduces
the bounded candidate scan; it never writes game memory or advances the save.

Checked 30 October 2026 on Windows Steam FM27 `27.0.0+2486695`.

## Implemented

- `builds.py` selects the FM27 profile using the DLL PE timestamp and image size,
  then verifies player, human-manager and tactic RTTI names and displacements.
  The legacy FM26 profile is retained with RTTI checks; it was not live-tested
  during this upgrade. Unsupported layouts fail before player decoding.
- The UI engine and live CLI use the selected player address. Manager and tactic
  readers use the same profile. Finance field offsets are separate by build.
- The existing 968-byte player parser is retained. The historical GRF reader remains available.
  Parsed population checks reject implausible ability, date and attribute data.
- Automatic selection falls back to the sole employed human manager when the
  configured manager name does not match. Multiple employed humans are not guessed.
- Refresh can fall back to attach without recursively deadlocking its lock or
  closing the same process handle twice. Failed attach clears the previous snapshot.
- `python agent/probe_build.py` rediscovers RTTI addresses read-only without
  dumping player data. This is diagnostic evidence, not automatic support for
  unknown field layouts.
- FM27 reads its native live calendar at RVA `0x56ad378`, on attach and refresh.
  A changed day triggers a full scan to discover newly created/loaded records.
  Cached names are reused only when address, UID and DOB all still match.
- Explicit, validated phase configurations live in `tactics/*.json`, scoped to
  game and club UID. Rangers (club 1570) defaults to the observed 3-2-5. The
  **Edit phase positions** dialog changes both phases and persists them locally.
  The active scoring formula is documented in [community positional Meta](matchlab_ratings.md). Labels do not introduce undocumented role weights.
- Reputation values outside 1..10,000 no longer enter the market curve or chart.
  The live population contained 1,248 invalid reputations, including 65,535
  sentinels. These poisoned an early CA bucket and flattened the entire monotonic
  curve. Unknown reputation now produces no market-gap bonus or price claim.

## Local evidence

The game was opened with `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` only.
No game memory or save file was written, no mod injected, and no save uploaded.

| Item | FM27 value | Evidence |
|---|---|---|
| PE timestamp / image size | `0x6adfb11c` / `0x19e69000` | Loaded DLL header |
| ACTUAL_PLAYER vtable RVA | `0x4d27228` | RTTI, displacement 0 |
| HUMAN_NON_PLAYER vtable RVA | `0x4cc08d8` | RTTI, displacement 1088 |
| TACTICS_CREATOR_ARRAY vtable RVA | `0x4db8cc8` | `simatch` RTTI, displacement 0 |
| Native live calendar RVA | `0x56ad378` | `0x07ea1cb6` on 1 July, `0x07ea12b8` on 3 July |
| Players parsed | 24,402 | Live attach, 16.5 seconds |
| Refresh | 24,402, about 0.6 seconds | Same running process |
| Manager | No Marty No Party McCurley, Rangers | Memory and club screen |
| Transfer budget | 2,000,000 at finance +1988 | Budget dialog |
| Original transfer budget | 2,000,000 at +1992 | Adjacent duplicate; meaning provisional |
| Wage ceiling | 547,087 at +2056 | Exact budget dialog match |
| Wage committed | 537,087 at +2068 | Exact budget dialog match |
| Wage headroom | 10,000 | Ceiling minus committed; club screen match |

Nedim Bajrami's visible technical, mental and physical attributes matched the
FM27 profile screen, as did DOB 28 February 1999, height 181 cm, wage 20,000 per
week and contract expiry 30 June 2027. Josh Gentles' 1,000 weekly wage matched the
contracts message. Hidden attributes and CA/PA passed range checks; these were
not independently checked against an FM27 editor.

The manager's other RTTI vtable at `0x4cc0888` has displacement 1128. Applying
the existing manager name offsets to that subobject gives incorrect results;
the reader intentionally uses the 1088-displacement subobject.

## Known limits

- This is one tested build and save, not universal FM27 support.
- FM26 still uses an estimated date. FM27's old +932 stamp heuristic has been
  replaced. The native calendar encodes year in bits 16..31, day in bits 0..8,
  and time state in bits 9..15. Invalid/unreadable live clocks fail the read;
  they do not silently fall back to stale player stamps.
- Tactic arrays and their slot vectors remain readable. Their active selection,
  exact phase role meanings and current formation are not established. The existing
  3-4-1-2 remains available as a legacy configuration. Rangers now uses an explicit
  3-2-5 configuration from the actual screen, with three CBs, two DMs, two AMCs,
  AML/WBL and AMR/WBR pairs, one ST and GK. It must be updated when tactics change.
- Loans, recruitment interest, work permits and asking-price semantics retain
  the existing model's limitations. The FM26 claim that value is asking price
  has not been independently reconfirmed for FM27. Budgets were checked in GBP;
  other display currencies were not tested.
- Player identity remains the record address, not UID. Date-changing refreshes
  now rescan automatically. New records created within the same day still require
  Re-read memory. Different saves with the same club use the same explicit preset;
  review the configured phases when switching careers.

## Public work worth building on

1. [rhiever/fmsave](https://github.com/rhiever/fmsave), MIT licensed. Its
   [experiment/fm27-bounded branch](https://github.com/rhiever/fmsave/tree/experiment/fm27-bounded)
   has opt-in support for this exact preview build, selected player/club/nation/
   competition/finance readers and explicit rejection of unsupported readers.
   [Issue 31](https://github.com/rhiever/fmsave/issues/31) documents changed section
   schemas and the maintainer's validation work. This is the strongest reusable
   code candidate for a future save-file backend. It requires Python 3.12+, while
   the current local runtime is 3.11; it was not installed or vendored here.
2. [chilliesdev/fmseasonhub-re](https://github.com/chilliesdev/fmseasonhub-re)
   documents FM26 native-memory roots and layouts. Its inspected repository did
   not declare a license, and it is not an FM27 drop-in reader. No code copied.
3. [ImmersiveFM's developer Reddit thread](https://www.reddit.com/r/footballmanager/comments/1wsh787/immersive_director_of_football_mod_now_available/)
   describes a related director-of-football companion. The developer's
   [download changelog](https://immersivefm.app/download) reports FM27 support in
   v0.69.0 on 29 October and specifically mentions changed wage-budget handling.
   Useful corroboration and product ideas; no reusable source license established.
4. [Reddit discussion about FM27 exports](https://www.reddit.com/r/footballmanagergames/comments/1wof0tn/no_support_for_exporting_player_data_in_fm27/)
   supports keeping a memory/save reader rather than depending on a return of
   native player exports. It does not provide working offsets or reader code.

FM27-named repository searches also returned unrelated projects: `fm27-scan`
was a conference badge scanner, and `fm27-dashboard` did not establish a usable
licensed native reader. Names alone are not compatibility evidence.

No third-party code was copied. This implementation builds on Rosebot's own
RTTI method and the local measurements above. fmsave remains a promising next
backend for fixtures, histories and other data that live memory does not yet expose.

## Checks

Run `python -m unittest discover -s agent -p "test_*.py"` (23 passing tests). The build
tests cover rebasing, both profiles, unknown builds, wrong manager subobjects,
unreadable headers and shifted player records. The existing rating tests protect
the active positional Meta and selection policy.

Additional checks cover time-bit masking, leap-year/date validation, rescan after
a day change, rejected malformed tactics, club/game scoping and dual-phase wing
eligibility. Live attach read 24,402 players and 3 July from the calendar; Rangers
analysis initially defined all eleven slots but left the winger/wing-back pairs
unfilled under the old requirement for familiarity 15 in both phases. The current
selection policy admits attacking-position specialists and warns about defensive
familiarity. A later live review selected all eleven players, including Gassama
at AML/WBL and Yokota at AMR/WBR. See [workspace scoring](workspace.md).
The reputation regression verifies that 65,535 sentinels cannot flatten a valid
curve. Browser checks covered the date label, configured formation, phase editor
and saving its eleven phase pairs. The invalid-configuration API returned HTTP 400.

For a later patch, run `python agent/probe_build.py --date YYYY-MM-DD --output
agent/results/build_probe.json` using the date displayed in FM. The report includes
RTTI candidates, profile support, the validated clock and possible new clock RVAs.
Candidate addresses are never automatically activated. At least two different
in-game dates and field comparisons are required before trusting another profile.

Live HTTP checks passed for status, manager detection, clubs and Rangers' full
manager analysis (11 slots and the verified budget). The local Chrome dashboard
rendered the FM27 build, 24,402 players and automatically selected Rangers.
Clicking Update completed and displayed `0.6s`. Desktop UI inspection used the
computer-use skill because the in-app browser host was unavailable and the
Playwright runtime could not load. Browser console capture and mobile layout
were not tested. Python compilation, inline JavaScript syntax and diff whitespace
checks passed.

## Men's-only population (11 November 2026)

Rosebot now filters the shared player population before market fitting, squad
analysis, world ranks and recruitment. Sheet export rejects unfiltered or legacy
snapshots whose player categories are unknown. Both attach and refresh apply the
filter; refresh retains the full address cache so exclusions are not mistaken
for retired players.

On 27.0.1+2494687, player+0x2A1 bit 0x10 identifies women's records (clear means
men). This was discovered by comparing every bit in the 968-byte records with
club+0xB9, independently documented at
https://github.com/barak14/fm-editor/blob/main/docs/fm27/memory-layout.md .
Across this save's 53,845 club-attached records the bit agreed in every case:
37,615 men and 16,230 women. It was the only bit with fewer than ten mismatches.
Known witnesses include Haaland, Kane, Mbappe and Yamal (clear), and Bonmati,
Kerr, Girma and Putellas (set). Free-agent witnesses include Benzema and Eriksen
(clear), Dunn and Leupolz (set). Other bits in the same byte are independent,
so the reader masks 0x10 instead of comparing the whole byte.

The complete 61,239-record population splits into 42,281 men and 18,958 women,
including 4,666 male and 2,728 female unattached players. All 72 Rangers club
players remain. A readable club flag disagreeing with the person flag fails
closed. This person offset is enabled only on the verified November patch.
Older supported builds use their club flag (FM26 +0x161, FM27 +0xB9); players
without a readable category on those builds are excluded, not assumed male.
No game memory is modified.
