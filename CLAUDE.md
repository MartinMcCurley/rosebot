# CLAUDE.md

Guidance for Claude when working in this repository.

## What Rose-bot is

### FM27 update (30 October 2026)

Windows Steam FM27 `27.0.0+2486695` now has an experimental build profile in
`RoseAI/src/rose_scanner/builds.py`. Read `docs/fm27_upgrade.md` before memory work.
`fm26.py` remains the shared player parser; vtables and finance offsets now come
from the detected profile, never the legacy constants below. Unknown builds are
rejected. Run `python agent/probe_build.py` for read-only RTTI discovery after a
patch, and `python agent/test_builds.py` for compatibility guard tests.

Correction to the older date claims below: the modal player stamp is an estimate.
FM27 uses the verified native calendar at profile RVA `0x56ad378`: year is the
high 16 bits, day-of-year the LOW NINE bits; bits 9..15 are time state. Verified
on 1 and 3 July. Do not use `decode_dob` for this field or add a day to stamps.
The FM26 estimate remains labelled as such. Date-changing refreshes rescan players.

The active FM27 tactic is still not decoded. `tactics/fm27_rangers.json` records
the observed 3-2-5 DM 2AM Wide, including AML/WBL and AMR/WBR phase pairs. The
UI supports editing these positions and labels; presets are scoped by game and
club UID. This is explicit configuration, not live tactic detection. Use Match Lab 13b
scoring with the documented phase-familiarity adjustments; role labels are descriptive.

An AI manager for Football Manager 26. It reads the game's memory live, scores
every player, and tells the user what to do. Windows x64. **No administrator
rights needed** - `OpenProcess` with `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`
succeeds as a normal user. (Older docs in this repo claim otherwise; they are wrong.)

## Status: the memory reading is SOLVED

Do not re-derive this from scratch, and do not use Cheat-Engine-style value
scanning - it cannot work here (see "Dead ends" below).

Read from live memory in ~15 seconds, for all 124,060 players:

| what | where |
|---|---|
| the player record | `db::ACTUAL_PLAYER`, 968 bytes, contiguous pool |
| 54 attributes | `+351`, **1..100 scale**, displayed = `max(1, round(raw/5))` |
| **8 person attributes** | `+760`, 1..20 — Adaptability, Ambition, Loyalty, **Pressure**, **Professionalism**, Sportsmanship, Temperament, Controversy |
| 15 position ratings | `+336`, 1..20 |
| height / reputation / CA / PA | `+558` / `+606,608,610` / `+612` / `+614` |
| **transfer value = asking price** | `+564` u32 |
| **nationality** | `+752` -> `db::NATION`; name `+24`, code `+40` ("ENG"), nationality `+48`, each one pointer to u32 length + UTF-8 (`fm26.read_text`) |
| unique ID | `+660` (repeated at `+664`) |
| date of birth | `+784`, packed `(year << 16) \| day_of_year` |
| first / surname / display name | `+728` / `+736` / `+744`, each a 2-hop pointer chain |
| contract | `+816` -> `db::FULL_CONTRACT`; wage at `+32`, expiry at `+72` |
| **club** | `+304` -> `db::TEAM`; `+48` -> `db::CLUB`; `+256` -> short name |
| team's league | `db::TEAM +80` -> `db::COMP`; teams sharing it are rivals |
| **the club's money** | `db::CLUB +336` -> `db::CLUB_FINANCE`; transfer budget `+1996`, wage ceiling `+2064`, wage bill `+2076` |

**Do not use player `+912` for the club.** It is a `db::CLUB` pointer and looks
right - Bellingham resolves to RM, Haaland to BVB - but two players at the same
club give different answers there. It is a favourite or youth club. The real
affiliation is `+304`.

The in-game date is derived at attach, not hardcoded: FM stamps it on a
per-player structure, so the correct packed date occurs ~124k times, far more
than any other. `engine.py:_find_game_date` scans two candidate years (from the
1st percentile of contract expiries) and takes the mode. Verified 2032-05-19
against five players' displayed ages.

**`RoseAI/src/rose_scanner/fm26.py` is the single source of truth for offsets.**
Every constant is there with a comment explaining how it was verified. Read it
first; do not duplicate offsets elsewhere.

Full derivation, evidence and the reasoning that went wrong on the way:
`docs/memory_mapping_player_attributes.md`.

## How the offsets were found (repeat this after an FM patch)

`game_plugin.dll` - the 491 MB native SI core inside the Unity shell - ships
with **MSVC RTTI intact**. 6,226 class names sit in it as plain text, including
SI's own data model (`db::ACTUAL_PLAYER`, `db::FULL_CONTRACT`, `db::CLUB`...).
From a class name you reach its objects:

```
TypeDescriptor        = name_address - 16
CompleteObjectLocator = search .rdata for the TypeDescriptor's RVA
vtable                = (address holding the COL pointer) + 8
instances             = anything on the heap starting with that vtable pointer
```

Offsets are per-build. After FM updates:

1. `agent/jobs/job03_rtti_and_anchor.py` - re-dump the RTTI class names
2. `agent/jobs/job05_vtables.py` - recover the vtables and instance counts
3. update `VTABLE_RVA` in `RoseAI/ui/engine.py` and `RoseAI/src/rose_scanner/live.py`
4. `agent/jobs/job07_layout.py` / `job08_attrmap.py` - re-confirm the field offsets

Everything in `agent/done/` is a working example; copy one and edit.

## Running it

```
Start-Rose.bat                      # the app: local server + browser UI
python -m rose_scanner.live         # CLI: summary, --uid N, --csv out.csv
```

Rose-bot serves on 127.0.0.1:8766 (8765 is reserved for FMSuperScout). Stdlib only - no Flask, no numpy, no pip
install. `RoseAI/ui/engine.py` does the reading and scoring, `server.py` is the
HTTP layer, `index.html` is the whole UI in one file.

## The agent job runner - how to do memory work

`agent/` exists because Claude cannot type into a terminal on this machine.
Drop a `.py` file into `agent/jobs/`, the runner executes it against live FM and
writes output to `agent/results/`, which Claude reads directly.

- `agent/memkit.py` - dependency-free memory toolkit: process/module/region
  enumeration, reads, and regex-based structural scans at ~180 MB/s (no numpy)
- `agent/job_agent.py` - the watcher; `Start-Rose.bat`'s sibling `start_agent.bat`
- jobs get UTF-8 stdout forced (player names carry accents; cp1252 crashes)

The user must have FM running with a save loaded, and the agent window open.

## Scoring - which parts are fact and which are opinion

Facts read from memory: attributes, CA, PA, reputation, age, wage, expiry, names.

Opinion, and open to argument: the squad-depth policy in `manager.py` and the
bid multipliers in `manager.py:_bid`.

**Active policy, 15 November 2026:** use Match Lab Study 13b exclusively for
Meta, selection, recommendation quality and natural/tactical ranks. Coefficients
and provenance are in `weights/matchlab-13b.json`, implemented in `ui/matchlab.py`.
The app ignores old model preferences. There is no GRF/role comparison UI.
Legacy implementations and weight files are preserved for historical reproduction.
Do not re-enable them without a new user instruction.

`engine.position_fit` applies actual-position familiarity/20. `manager.slot_fit`
averages the IP and OOP fit. `slot_eligible` requires 15+ in each actual phase
position; the first position in each phase list is authoritative. Other entries
are legacy cover labels and do not waive familiarity. There is no unrestricted
fallback. Missing weighted attributes exclude players. CA is a tuple tiebreak,
not an additive bonus. The familiarity multiplier is a Rosebot heuristic, not
a verified Genie Scout rule. Meta never includes it: `best_position` selects the
highest attribute score among natural (20) positions, falling back to 15+ only
when no natural position is scorable. `world.Rankings` keeps separate attribute
boards (15+ at the compared position) and tactical boards (15+ in both phases).
The default world rank is at the Meta position; the drawer exposes all natural
positions and the tactic rankings. Ranking includes every scorable player in
the loaded save, keys identities
by record address (UIDs repeat), and caches only for the same players list/date.

Match Lab scores are position-specific weighted means on a 0–100 scale.

Transfer value IS stored (`+564`), **and it is the asking price.** Checked
11 Sept 2026 against FM26's Hidden > Asking Price column for 14 players: all 14
within 2% of +564, the gap being display rounding (500 under 100K, 5,000 to
400K, 25,000 above). A forward search (record, contract, two pointer hops) and a
reverse one (every heap object pointing at the player) found no other figure.
`manager.asking_price` uses it directly. The old `_bid` multiplied value by
0.6-1.8 and rounded to the nearest 100,000, which priced every non-league
player at nothing - do not bring a multiplier back without new evidence.
18% of players at a club have value 0 - mostly academy players at big clubs.
That is an unknown price, not a free one: `asking_price` returns None and
`signable` rejects them. Free agents (no team) cost no fee.

Three findings worth preserving:
- eight of FM's thirteen hidden attributes were missing until September 2026.
  They are not in a separate person object - all three `db::ACTUAL_PLAYER`
  vtables (`+0`, `+648`, `+688`) sit inside the same 968-byte record, so the
  person data is inherited into it, and the eight sit at `+760` stored 1..20.
  A census of all 968 byte columns found it is the *only* contiguous
  attribute-shaped run left unclaimed anywhere in the record
- attributes carry real sub-precision (only 46.6% of raw values are multiples of
  5), so Rose-bot ranks two "14 Acceleration" players correctly and a human cannot
- the mispricing in FM is age, not reputation: only 45 of the 532 players at
  CA 150+ are 22 or under, and reputation barely charges for that scarcity

## Attach cost - read this before adding anything to the attach path

Attach reads about 4.8 GB of the game's private heap. Measured on Martin's
machine, one pass costs roughly:

```
  10.5s   a sweep with one 8-byte needle
 +7.6s    for each additional needle in the same sweep
```

So the expensive thing is **needles**, not passes, and a second sweep is nearly
as cheap as a second needle. Attach was 62.8 seconds because it made seven
separate passes: one for players, four for manager vtables, two for candidate
date years.

It is now 19.9 seconds:

- `_sweep(h, needles)` walks the heap ONCE for every needle at the same time
- only **one** manager vtable is scanned (`0x44a5238`). The other three in
  `HUMAN_VT_RVAS` are sub-object vtables of the same objects or neighbouring
  classes; every manager they found was a duplicate or had no name. Scanning
  all four cost 23 seconds and found nothing extra.
- the in-game date no longer needs a sweep at all. It is stamped at record
  **+932**, and the mode across the squad is the answer (10,437 records say
  2025-06-30, next best 1,805). Collected while records are being parsed, so it
  is free. `_find_game_date` survives as a fallback if the mode is unconvincing.
- `tactic.read_arrays` still needs its own pass, so it is cached per attach.
  First manager view 11s, every one after that 0.5s.

**If you add a needle to attach, you are adding about 7.6 seconds.** Prefer
deriving a value from records already read, as the date now is.

The UI polls `/api/status` during attach and shows the phase, the percentage and
an elapsed clock, because a silent 20-second button reads as a broken one - that
is exactly how this was reported ("I clicked attach and get no response").

## Dead ends - do not repeat these

- **Binding a handler to an element that is not in the markup.** `index.html` is
  one file with one inline script. A top-level `$('#x').onclick = ...` where
  `#x` does not exist throws at load and every handler defined AFTER it is never
  bound - so the page renders perfectly and no button does anything. This shipped
  twice: the pitch controls `#phaseIP`/`#phaseOP` and the whole manager panel
  were referenced in script but never added to the HTML, which killed the Attach
  button on line 253 of a 700-line file. Bind through the `on(sel, fn)` helper,
  which no-ops on a missing element, and keep the `window.onerror` banner that
  now makes a dead script visible instead of silent.

  Check for it with:
  ```
  ids  = set(re.findall(r'id="([^"]+)"', html))
  refs = set(re.findall(r"\$\('#([A-Za-z0-9_-]+)'\)", html))
  print(refs - ids)      # must be empty
  ```
  and validate the script with `node --check` after extracting the `<script>`
  block. Both are seconds of work and would have caught this immediately.

- **Diagnosing a UI complaint without opening the UI.** "I click attach and
  nothing happens" was read as "attach is slow" and answered with three rounds of
  performance work. The performance work was real - 62.8s to 19.9s - but it was
  not the bug. One look at the browser console said
  `Cannot set properties of null (setting 'onclick') at :253` and named the cause
  exactly. When the report is about the interface, look at the interface first.

- **Cheat-Engine value scanning.** Scan-change-rescan cannot narrow FM
  attributes because you cannot force one to change on demand. The old
  `rose_scanner` scan/filter CLI is a museum piece; leave it, do not build on it.
- **Genie Scout's hardcoded RVA** (`base + 0x4697278`). Stale, and it anchored on
  a shortlist object anyway. Use the RTTI route.
- **Assuming FM24 behaviour still holds.** FM26 is a Unity rewrite. Ctrl+P is
  Preferences now, not export. Verify, do not carry over.
- **Exact-match searching for a number the UI has rounded.** Transfer value was
  declared "not stored" because a search for Genie Scout's displayed 32,566,530
  found nothing. The stored figure is 32,566,534 - four units out. Always search
  money and other rounded quantities with a tolerance, and prefer cross-player
  agreement at a fixed offset over an exact hit anywhere.
- **Concluding data "is not stored" from failed targeted searches.** Four
  separate searches said names were absent. All four tested the same wrong
  assumption - the pointer lands on `record+12`, not `record+0` or `record+16`.
  A negative result only rules out what you searched for. When tempted to
  conclude absence, do an assumption-free sweep instead: walk every pointer out
  of the record and print whatever text is there.

## Human-managed clubs (SOLVED)

`db::HUMAN_NON_PLAYER` vtables `0x4485dd8 / 0x4486038 / 0x44a51e8 / 0x44a5238`.

```
manager +80  first name       (same 2-hop chain as players)
        +88  surname
        +168 -> db::FULL_CONTRACT; +16 -> db::TEAM = the club he manages
```

`engine.py:_find_managers` and `manager_club` do this at attach.
`server.find_user_manager` now looks for **Martin McCurley** by exact name
(case-insensitive), configurable with `ROSE_MANAGER_NAME`. An employed
"Rose Bot" is a fallback for older saves. Rose Bot is the assistant's name,
not a required name for the user's manager.
Verified: Martin McCurley -> RAN, Rose Bot -> Celtic.

A save can hold **two humans with the same name**. To skip a season Martin
added Rose Bot, retired him, then added a new Rose Bot who took Hornchurch. A
retired manager's record stays in memory with +168 (contract) null, so the
save (11 Sept 2026) has one "Rose Bot" with no club and one running HOR.
Matching the first name picked the retired one and the UI said "no manager
named Rose Bot found". `server.find_rose` now prefers the one with
a club, and `server.club_rows` pins every human-managed club to the top of the
dropdown - Hornchurch has 12 contracted players in pre-season and ranked ~997th,
outside the 16-player / top-400 cut. Diagnosis: `agent/done/jobh1_rosediag.py`.

## The tactic (formation SOLVED, roles NOT)

Found through RTTI in the same way. Only clubs with a human-created tactic have
one, which is itself a useful signal.

```
TACTICS_CREATOR_ARRAY   vtable rva 0x4590e48   (10 instances; only Celtic's is populated)
  +0x20 begin  +0x28 end  +0x30 cap     vector<TACTICS_CREATOR*>   (8 saved tactics)
  +0x40 db::TEAM                        the club it belongs to

TACTICS_CREATOR         no RTTI of its own - not polymorphic, reached only through the array
  +0x08 begin  +0x10 end  +0x18 cap     vector<SLOT*>              (11 for a real tactic)

SLOT                    48 bytes, allocated 0x40 apart
  +0x28 u16 column mask   one bit set; bit order is left to right
  +0x2a u16 line mask     0x20 = keeper; outfield lines in bit order, back to front
  +0x2c u8                0x02 in every tactic seen so far
  +0x2d u8                1..7, varies by slot and by saved tactic - NOT DECODED
  +0x2e u8                0x01 in every tactic seen so far
  +0x2f u8                0 or 1 - NOT DECODED
```

**The shape is now DERIVED from this, not configured.** `manager.SHAPE` used to
be Celtic's strikerless 3-4-3 typed in by hand, and it stayed that way when the
save changed to Arsenal, so a squad was being picked against a shape its club
does not play. `tactic.derive_shape` turns a memory-read eleven into the slot
list instead, and `manager.use_shape` points the module at it per run.
`DEFAULT_SHAPE` is the fallback for a club with no readable tactic.

**Our human manager's club uses the screenshot-supplied tactic** (updated
16 Oct 2026). `manager.ROSE_SHAPE` is declared, not read: **3-4-1-2** with
BGK | BCB NCB BCB | AWB CHM CHM AWB | AP | CHF CHF in possession, and
SK | WCB CB WCB | HWB DM DM HWB | SCM | SCF SCF out of possession.
The old 3-4-3 preset is superseded. The memory reader currently returns saved
formation candidates, not a verified active tactic or decoded phase roles.
A slot tuple may carry a tenth element, the
out-of-possession positions; `slot_fit` then charges the familiarity discount
per phase (geometric mean) and `slot_covers` makes either phase's positions
eligible. The server passes `own_club` when the team belongs to the detected
user manager (Martin McCurley by default).
It also replaces the fallback for clubs with no saved tactic (AI clubs have
none). Every club's dropdown offers it first, then the saved tactics. If Martin
changes his tactic in FM, ROSE_SHAPE has to be edited by hand.

### Which saved tactic is live: NOT IN MEMORY. Do not hunt this again.

Tested directly on 10 September 2026, not inferred:

- no pointer in `TACTICS_CREATOR_ARRAY`, `db::TEAM` or `db::CLUB` equals any
  creator address
- a full-heap scan for a creator's address finds it referenced **once**, by the
  vector that owns it
- no creator holds a name pointer, so saved tactics cannot even be labelled

So Rose Bot reads every saved tactic, keeps the ones that decode to eleven with
one keeper, picks the one the squad fits best, and lets the user override it in
a dropdown. Arsenal has 8 saved tactics and 2 full elevens, both 3-4-3 with
identical fit, so the override matters. If you want this properly solved, the
route is the **selected XI**, not the tactic list.

### What the masks mean

- the line mask is not spatial: the keeper is `0x20`, between two outfield bits.
  Across every tactic at two human clubs, outfield play uses exactly bits 2, 3
  and 6, and ascending bit order is back to front - confirmed by a 5-1-3, whose
  five sit on bit 2 and three on bit 6
- the column mask has one bit set, values 0 and 2..11, and **bit 0 is centre** -
  a lone player in a band uses it and so does the keeper. Beyond that it is not
  linear and is NOT cracked: a back three is {2,5,11}, a back four {2,6,7,11}, a
  back five {2,6,7,10,11} or {3,4,6,7,11}. Ascending order does run left to
  right, which is all the drawing and the position derivation need
- a back three is three centre-backs, not DL/DC/DR. Reading it the naive way put
  Arsenal out with two full-backs and one centre-half

The role and duty bytes are still raw. `+0x2d` runs 1..7, rises towards the
opposition goal and differs between two saved copies of the same shape, which is
the signature of individual **mentality** rather than of a role - but that is a
reading, not a proof, so nothing is inferred from it. To crack them, change one
role in-game and re-read the same slot: a two-minute experiment with the user at
the keyboard beats any amount of inference.

## Who can actually be signed (11 Sept 2026)

`manager.signable` gates, hard ones first:

- **Work permit.** For a club in England, Scotland, Wales, Northern Ireland or
  Ireland whose squad reputation is at most `WORK_PERMIT_MAX_REP` (4200), only
  ENG/SCO/WAL/NIR/IRL nationals are in the market - below the professional
  leagues a club does not get a permit. 4200 is measured on this save: National
  League median 3,919, League Two 4,564, Hornchurch 3,326. Elsewhere in the world
  nationality is not gated. Only one nationality is stored at +752; a second
  nationality is not read, so dual nationals can be wrongly excluded.
- no asking price in the game (value 0 at a club)
- asking price above the transfer budget; wage above the wage headroom
- the reputation, ambition and loyalty gates (REP_STRETCH, REP_IMPOSSIBLE...)

FM's own "player interest" (Very interested ... Doubtful ... Not interested) is
worked out when you filter - `PERSON_INTERESTED_FILTER_RULE` is a filter rule
class - and is not stored. The gates above approximate it; they have not yet
been checked against FM's filter.

**Loans in** (`analyse`, `loans_in`). Who a club would lend is inferred, not read
(the loan-listed flag is not decoded): aged 18 to 23, outside his club's top 18 by
ability across all its teams (`LOAN_SPARE_RANK`), from a club whose squad
reputation is at least ours, same nationality rule. A loan has no fee; the cost
is the wage share the parent club names when you ask, which is not in the save,
so Rose Bot assumes the whole wage and requires it to fit the wage headroom.

## Human-managed clubs are not a market

Every player at a club run by another human is excluded from targets and
bargains. A person does not sell you his best player because the numbers add up,
so the recommendation cannot be acted on.

**Filter on the club, never the team address.** A club owns several `db::TEAM`
objects - first team, B team, under-21s - and a manager's contract names only
the senior one, so matching team addresses leaves most of his squad in the
market. That is how a Rangers player came through as an Arsenal target.

## Squad depth policy and recruitment (Martin's rules)

Implemented in `manager.py`; the reasoning behind each guard is in comments.

**Squad depth**
- two players for every position, three keepers
- a backup only counts as cover at >= 75% of the first choice AND >= 55 ability,
  otherwise the slot reads as uncovered (a 43-ability teenager was making a
  centre-back position look covered)
- the bar to clear is the second choice's ability, floored at `XI average - 20`,
  so an academy number cannot set the standard
- never recommend cutting below 20 players or three keepers

**Loan or sell** (September 2026, tightened by Martin)
```
loan   if age <= 22 AND (PA - CA) / PA >= 0.20
sell   otherwise
```
- "20% of his potential still to reach" is `(PA - CA) >= 0.20 * PA`. A 22-year-old
  on 118 with 143 potential is 17.5% unrealised, so he is a sale, not a loan.
- under-21s below 60 ability are academy players, not transfer decisions
- the rule is deliberately NOT softened by whether the player's ceiling clears
  the bar. Where it does not, the loan card says so rather than overriding it.

**Recruitment - ability per pound, biased to players still growing**
- `value_score(gain, bid, reference_fee) = gain / (1 + bid / reference_fee)`.
  A free transfer keeps all its gain, one at the reference fee keeps half, one
  at four times it keeps a fifth. `reference_fee` is a quarter of the club's most
  valuable player, so "cheap" is relative to the club rather than absolute.
- `gain` is measured against the PROJECTED ability, not current, so a young
  player who grows past the incumbent scores even if he is worse today.
- a candidate qualifies if he is better now OR (age <= 23 and his projected
  ability clears the bar by a margin). The second branch is what finds the cheap
  prospects; those cards say "he is N short today" rather than "+-N".
- `bargains` is a separate list: the best value in the game for this shape,
  ignoring where the weaknesses are. That is the "low value, high potential"
  question, as opposed to "fix my worst slot".
- candidates with unloaded attributes are excluded entirely - FM only fills
  attributes for selected leagues, so everyone else scores about 2/20 in every
  role and Rose Bot cannot judge them

**Team selection ranks on `slot_rating`: tactical fit, then CA, then record
address.** Tactical fit uses Match Lab 13b attribute scores and actual phase familiarity.
Meta reports attribute quality separately. Legacy role scores are informational
and are not a selection tiebreak.

## Player identity: use the record address, NEVER the uid

FM reuses unique ids. In this save, **937 of 31,332 records share a uid with
another player**: 35 carry the sentinel `0xFFFFFFFF` (Taarabt, Emenike, Martins
and other retired players), and un-named regens come in blocks of nine sharing
sequential ids across different clubs.

Anything keyed on uid therefore hands one player another player's numbers.
This was live: Denis Kosi (CA 90, PA 112) was being recommended as a bargain
projecting to 134, because `{r["uid"]: r}` had collapsed his row into a
nameless CA 111 / PA 155 regen's.

`engine.scored()` emits `address` (int) and `addr` (hex string), and every join,
every `used`/`claimed`/`seen` set, and `/api/player/<key>` now key on the record
address. `/api/player/` still accepts a uid for convenience but prefers `0x...`.
If you add a lookup, key it on the address.

## Repository layout

```
Start-Rose.bat            launch the app
RoseAI/src/rose_scanner/
  fm26.py                 OFFSETS AND PARSING - source of truth
  live.py                 CLI reader
  process.py regions.py winapi.py   low-level helpers (used by live.py)
  scanner.py cli.py offsets.py      superseded Cheat-Engine tooling
RoseAI/ui/
  engine.py               memory reading + market model + role scoring
  manager.py              shape, depth chart, buy/sell/loan policy, instructions
  tactic.py               reads the formation out of memory (see above)
  server.py               stdlib HTTP server and JSON API
  index.html              the entire UI
  names.py                optional name override from FM exports (rarely needed)
  weights.py              meta weights - the PL 2.1 formula, hand-maintained
  grf.py                  Genie Scout rating file (.grf) reader and writer
agent/                    job runner for memory work (see above)
names/                    optional name overrides; folders.txt lists extra paths
docs/                     memory_mapping_player_attributes.md is the real one;
                          roadmap_*.md predate the breakthrough - aspirational
gsg/                      Genie Scout install, kept for cross-checking values
```

## Conventions

- Python 3.10+, stdlib only in `RoseAI/ui/` - it must run on whatever Python the
  user has, with no install step
- Do not use emojis in code or documentation
- When claiming something about the game, verify it against memory or the UI and
  say which; do not present inference as fact
