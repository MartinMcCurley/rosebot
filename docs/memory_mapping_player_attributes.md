# Reading FM26 Player Attributes From Memory — SOLVED

Status: **working**. We read every player's full attribute set live from FM26's
process memory, verified against the FM UI and Genie Scout for two players.

Superseded the earlier approach entirely. The Cheat-Engine loop (scan a value,
change it in-game, rescan) was the wrong tool: FM attributes barely move and
you cannot force one to change on demand, so the candidate set never narrows.
Nothing below required a value to change.

---

## 1. The way in: RTTI

FM26 is a Unity shell around **`game_plugin.dll`** — 491 MB of native SI C++.
That DLL ships with **MSVC RTTI intact**, so every polymorphic class leaves its
mangled name in the data section as plain text. We pulled **6,226 class names**,
including SI's own data model:

```
db::PLAYER   db::ACTUAL_PLAYER   db::VIRTUAL_PLAYER   db::PERSON
GAME_PLAYER  GAME_TEAM           GAME_CLUB            GAME_CONTRACT
```

From a class name you can reach its objects, because MSVC's layout is fixed:

```
TypeDescriptor        = name_address - 16
CompleteObjectLocator = search .rdata for the TypeDescriptor's RVA
vtable                = (address holding the COL pointer) + 8
object                = anything on the heap whose first 8 bytes are that vtable
```

One aligned heap scan then enumerates every instance. No guessing.

| class | instances | stride |
|---|---:|---:|
| `db::ACTUAL_PLAYER` | 124,058 | 968 B |
| `db::VIRTUAL_PLAYER` | 13,570 | 80 B |
| `db::ACTUAL_PLAYER_AND_NON_PLAYER` | 2,966 | 1216 B |
| `db::PLAYER` (abstract base) | 0 | — |

`db::PLAYER` has no instances — it is the abstract base. `db::ACTUAL_PLAYER` is
the concrete class, and its records sit in one contiguous 968-byte-stride pool.

**No administrator rights are needed.** `OpenProcess` with
`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` succeeds as a normal user. The
earlier docs assumed otherwise; that assumption was never tested.

---

## 2. Record layout — `db::ACTUAL_PLAYER`, 968 bytes

| offset | type | field |
|---|---|---|
| +0 | ptr | vtable (`db::ACTUAL_PLAYER`) |
| +336 | 15 × u8 | position familiarity, 1..20 |
| +351 | 54 × u8 | **attributes, 1..100** |
| +558 | u16 | height in cm |
| +606 | u16 | reputation (home) |
| +608 | u16 | reputation (current) |
| +610 | u16 | reputation (world) |
| +612 | u16 | **Current Ability**, 0..200 |
| +614 | u16 | **Potential Ability**, 0..200 |
| +660 | u32 | **unique ID** (repeated at +664) |
| +784 | u32 | **date of birth**, packed `(year << 16) | day_of_year` |
| +816 | ptr | **db::FULL_CONTRACT** for this player |

### db::FULL_CONTRACT (200 bytes, 144,357 instances)

| offset | type | field |
|---|---|---|
| +32 | u32 | **weekly wage** (exact; Genie Scout rounds it for display) |
| +72 | u32 | **contract expiry**, same packed date format as DOB |

Verified on five players. Smit reads 42,304 where the UI shows 42,300, and
Ferreira 13,317 against 13,320 - memory holds the true figure.

**Transfer value IS stored, at player +564** (u32). An earlier version of this
document said it was not. That was wrong, and the reason is worth keeping:
the search looked for Genie Scout's displayed 32,566,530 as an exact match, and
the stored figure is **32,566,534** - four units out.

Verified on 14 players: two against Genie Scout's own figure (Smit exact, Mills
out by 4) and twelve against the range FM shows in its squad view - all twelve
inside. It also behaves like a value across the population: median rises
monotonically with ability, from about 3,000 at CA 0 to 68 million at CA 170.

FM displays a RANGE derived from this single number - wide where the valuation is
uncertain (about value/3 to value*2 at 100k) and narrow where it is not (about
value/1.1 to value*1.02 at 30m) - collapsing to one figure when both ends round
the same way. Cole Palmer stores 34,283,520 and displays "£34M"; Dylan Ferguson
stores 428,902 and displays "£425K". Neither has a separate asking-price field
anywhere reachable, so a single displayed figure is rounding, not an exposed
asking price. A genuinely transfer-listed player would be needed to find that.

Age is **not stored** — FM derives it from the DOB, so derive it against the
*in-game* date, not the system clock. Wage, value and contract dates are not in
this record; they live in the contract object behind a pointer (not yet walked).

The DOB packing is why every day-count epoch search failed. `2010<<16 | 346` is
12 Dec 2010; `2010<<16 | 294` is 21 Oct 2010.

---

## 3. Attributes are 1..100, not 1..20

The single most useful finding. **`displayed = max(1, round(raw / 5))`.**

Only **46.6%** of stored values are exact multiples of 5; the other 53.4% spread
evenly across the remainders. So FM keeps real sub-precision that the UI rounds
away:

```
Alex Mills  Acceleration 14  ->  raw 68  (13.6)
            Pace         16  ->  raw 82  (16.4)
            Balance      16  ->  raw 80  (16.0)
```

Two players can both show "14 Acceleration" while one is 66 and the other 74.
For an AI opponent this is a genuine edge over a human: you see within-point
progression and true ranking that the game deliberately hides.

## 4. Position slots (+336, 15 × u8)

```
0 GK   1 SW   2 DL   3 DC   4 DR   5 DM   6 ML   7 MC
8 MR   9 AML  10 AMC 11 AMR 12 ST  13 WBL 14 WBR
```

Verified two independent ways across all 124,058 players:

- slot 1 has **zero** naturals — nobody is a natural Sweeper in a modern DB
- left/right pairs come out symmetric: ML 3,575 / MR 3,719 · WBL 3,779 /
  WBR 2,772 · DL 9,454 / DR 9,850 · AML 11,098 / AMR 11,794
- DC (21,476) > ST (18,615) > MC (17,384), which is the expected shape
- the two "foot" columns are high exactly on slots 2, 6, 13 (the left-sided ones)

## 5. Attribute columns (+351, 54 × u8)

54 = **14 technical + 14 mental + 8 physical + 11 goalkeeping + 5 hidden +
2 feet**. The 8 personality traits (Ambition, Loyalty, Pressure,
Professionalism…) are *not* here — they belong to the person, not the player,
which is why staff have them too.

**All 54 columns are named** — see `RoseAI/src/rose_scanner/fm26.py`.

### 5a. The other eight hidden attributes (+760, 8 x u8) - solved 2026-09-10

The claim above that the 8 personality traits "belong to the person, not the
player" is right about the ownership and wrong about the storage. There is no
separate person object to chase: all three `db::ACTUAL_PLAYER` vtables sit
*inside* the same 968-byte record, at `+0`, `+648` and `+688`, so the person
data is inherited into it. The eight sit at **+760**, stored **1..20** rather
than 1..100, wedged between the common-name pointer and the date of birth.

Found by census rather than by guesswork. Taking all 968 byte columns across
31,332 players with attributes loaded, and excluding everything `fm26.py`
already names, `+760..+766` is the **only** contiguous run of columns that
behave like an attribute (>=98% of values in 1..20, all 20 distinct values
seen), and **no** unclaimed column anywhere in the record sits on the 1..100
scale. `+767` sits just outside that run: same range, but low-skewed with a
cliff after 8 and about 4% genuine zeros.

Named from players, not from the order:

| offset | attribute | the evidence |
|---|---|---|
| +761 | **Ambition** | Mbappe, Haaland, Bellingham and Kimmich all 20; highest CA correlation of the eight at +0.38 |
| +762 | **Loyalty** | Callum McGregor 20 and James Forrest 20, both one-club men, against Enzo Fernandez 2 |
| +764 | **Professionalism** | Kane, Kimmich, Modric and Odegaard all 20 |
| +767 | **Controversy** | Vinicius Junior 20, the highest in the save, and the only low-skewed column |

The other four follow from the order: the first seven are alphabetical
(Adaptability, Ambition, Loyalty, Pressure, Professionalism, Sportsmanship,
Temperament) with Controversy appended at the end, which is what you would
expect from an attribute added to the database years after the rest.
Independently consistent: `+765` is the most anti-correlated with Dirtiness,
which is Sportsmanship's signature, and `+766` the most anti-correlated with
Aggression and with Controversy (-0.22), which is Temperament's.

**Worth a Genie Scout spot-check** on any one player - the four named columns
are solid, the four positional ones rest on the alphabetical argument.

### 5b. The club's money (db::CLUB_FINANCE) - solved 2026-09-10

`db::CLUB +336` -> `db::CLUB_FINANCE`, all u32 in the save's currency:

| offset | field | read on this save |
|---|---|---|
| +1996 | transfer budget remaining | 5,000,000 |
| +2000 | transfer budget as granted | 5,000,000 |
| +2064 | wage budget ceiling, p/w | 683,208 |
| +2076 | wage bill committed, p/w | 658,208 |

683,208 - 658,208 = 25,000, exactly what the Recruitment Budgets screen calls
Available - so this is confirmed against ground truth, not inferred. A third
copy of the budget sits at +2012 and a second ceiling at +2112.

**Club reputation is NOT readable.** It is not a u8, u16, u32 or float in
`db::CLUB` (out to 2048 bytes), in `db::TEAM` (out to 1024), or in anything
either points at two levels deep, tested against six elite clubs, Celtic and
three Highland League clubs. The RTTI name table has no reputation class
either - only filter rules and news items. What *is* readable is **competition**
reputation at `db::TEAM +80` -> `db::COMP +348` (Premier League and Ligue 1
1050, La Liga 1000, Scottish Premiership 950, Highland League 900). Rose-bot
uses the median reputation of a club's best eleven as the yardstick instead,
which gives Real Madrid 8300, Celtic 6550, Hearts 5900 and the Highland League
about 2500. Four jobs have already failed on the real field - do not spend
another session on it without a new idea.


Solved against five labelled players (2 goalkeepers, a centre-back, a defender
RLC and a striker), chosen so that every attribute differs from its rivals in at
least one player. 51 columns solved by direct constraint with **193 attribute
values checked and zero mismatches**. The last three (Flair, Teamwork,
Aggression at a26/a28/a45) fell out by elimination — no other permutation is
close, 11/15 agreement against 8/15 for the runner-up.

Four screenshot-read values disagree with memory and are worth a spot-check:
memory says Gary Robinson is Aggression 13, Flair 1, Teamwork 14 and Txomin
Martinez is Teamwork 9. Since the same records agree on every other value and on
all seven identity fields, the reading is the likelier error.

## 6. How it was verified

Two independent methods agreed on Alex Mills' record (#61961 @ `0x25527a64a98`):

1. searching the ID 2002131583 → offset +660
2. searching for his 36-value attribute multiset → matched **exactly 1** of
   124,058 records, the same one

Then every parsed value was checked against the FM UI and the Genie Scout
profile — all 36 visible attributes, all 5 hidden attributes, CA, PA, height,
all three reputation figures, DOB and both natural positions.

## 7. Player names - solved (after getting it wrong first)

Names ARE in memory, and reachable from the player record:

```
player +728 -> obj -> [obj+0] -> record+12   first name
player +736 -> obj -> [obj+0] -> record+12   surname
player +744 -> obj -> [obj+0] -> record+12   display name (usually null)
```

At the end of the chain sits a u32 length followed by UTF-8 bytes. The display
name is what FM puts on the shirt when it exists: Vinicius is
`Vinícius José` + `Paixão de Oliveira Júnior` in full, but FM shows
`Vinícius Júnior`. Most players have no display name and fall back to
first + surname.

All 124,060 names read in 2.8 seconds, verified against five known players
including accents.

### Why the first four attempts said "not stored"

Worth recording, because the mistake is more instructive than the answer.

The chain points at **record+12** - the length field. Every search looked for
pointers to record+0 (the record start) or record+16 (the text). Both returned
zero across all 4 GB, which was true, and useless. Four separate tests agreed,
which felt like convergent evidence but was really the same wrong assumption
tested four ways:

- searched for pointers to name-record starts: zero
- searched for pointers to the text: zero
- solved for a shared table base across five players: no consensus
- checked for a `DATABASE_TABLE<T>` for names: none exists

What finally worked was giving up on hypotheses entirely: walk every pointer out
of the record two levels deep and print any readable text found, whatever shape
it is in. That found it in four seconds.

**A negative result from a search only rules out what you searched for.** Four
failed searches for the wrong thing is not evidence of absence, however much it
feels like it. When the conclusion is "the data does not exist", the bar should
be an assumption-free sweep, not a stack of targeted misses.

## 7b. Club affiliation and the game clock - solved

```
player +304 -> db::TEAM (184-byte stride)
                 +48  -> db::CLUB (368-byte stride, 46,413 instances)
                           +256 -> short name: RAN, MCI, ARS, MUN, Celtic
                 +80  -> db::COMP   (the league - teams sharing it are rivals)
                 +120 -> db::STADIUM
db::CLUB +216 -> db::NATION, +248 -> db::CITY, +336 -> db::CLUB_FINANCE
```

Class identities confirmed by reading each pointer's vtable and resolving it
through its CompleteObjectLocator - RTTI works in reverse as well as forward.

**A false lead worth recording.** Player `+912` is also a `db::CLUB` pointer and
looked like the answer: Bellingham resolved to RM and Haaland to BVB. It is
wrong. Two players known to be at the same club gave *different* clubs there, so
it is a favourite or youth club. The test that caught it was cheap and should
have come first: take several players known to share a club and find the offset
where their pointers are equal. That single intersection found `+304` in twelve
seconds, after a 700-second memory sweep had found nothing.

The in-game date is not in the player record, but FM stamps it on a per-player
structure, so the correct packed date occurs about 124,000 times - far more than
any other value. Deriving it is a scan for the modal date in two candidate years,
taken from the 1st percentile of contract expiries (the minimum is unusable;
expired contracts linger). Verified as 2032-05-19 against five displayed ages.

## 8. Still open

- **asking price on a transfer-listed player** — RTTI has
  `PERSON_ASKING_PRICE_FILTER_RULE` and `PLAYER_HAS_MIN_RELEASE_FEE`. Neither
  Palmer nor Ferguson has one set, so finding the field needs a player who is
  actually listed with a visible asking price.
- **human-managed clubs** — `db::HUMAN_NON_PLAYER` (11 instances) is found and
  one instance resolves to its club, but non-player name offsets differ from the
  player ones and are unmapped.
- **`db::VIRTUAL_PLAYER`** — 13,570 instances at 80-byte stride, unexamined.
  Probably staff or unloaded regens.
- offsets are per-build; re-run `agent/jobs/job05_vtables.py` after any FM patch.

## 9. Using it

```
python -m rose_scanner.live                  # summary + top 20 by CA
python -m rose_scanner.live --uid 2002131583 # one player, every attribute
python -m rose_scanner.live --csv all.csv    # all 124,058 players
```

`VTABLE_RVA` in `live.py` is per-build. After an FM patch, re-run
`agent/jobs/job05_vtables.py` to recover it, then re-confirm the offsets with
job07/job08.

## 10. Tooling

`agent/` holds a folder-watching job runner: drop a `.py` file into
`agent/jobs/`, it runs against the live FM process and writes output to
`agent/results/`. `agent/memkit.py` is a dependency-free memory toolkit
(process/module/region enumeration, reads, regex-based structural scans at
~180 MB/s — no numpy needed).

`results/10_players.csv` is a full dump of all 124,058 players with IDs,
positions and raw attributes.

---

# The tactic (added September 2026)

## What is proven

`game_plugin.dll` exposes `TACTICS_CREATOR_ARRAY@simatch@@` through RTTI. Ten
instances exist in this save; only one has a populated vector, and its
`db::TEAM` pointer at `+0x40` is byte-for-byte the address the engine already
resolves for Rose Bot's Celtic. That is the confirmation the chain is right -
the link was not searched for, it was recognised.

```
TACTICS_CREATOR_ARRAY   vtable rva 0x4590e48
  +0x20 begin  +0x28 end  +0x30 cap    vector<TACTICS_CREATOR*>
  +0x40 db::TEAM

TACTICS_CREATOR         no type descriptor of its own - not polymorphic, so it
                        cannot be found by RTTI and is only reachable through
                        the array above
  +0x08 begin  +0x10 end  +0x18 cap    vector<SLOT*>

SLOT                    48 bytes, allocated 0x40 apart
  +0x28 u16   column mask, one bit set
  +0x2a u16   line mask, one bit set
  +0x2c u8    0x02 everywhere seen
  +0x2d u8    1..7
  +0x2e u8    0x01 everywhere seen
  +0x2f u8    0 or 1
```

Celtic's first two creators each hold eleven slots with an identical grid:

| line mask | slots | column masks (in bit order) |
|---|---|---|
| 0x20 | 1 | 0x0001 |
| 0x04 | 3 | 0x0004, 0x0020, 0x0800 |
| 0x08 | 4 | 0x0004, 0x0040, 0x0080, 0x0800 |
| 0x40 | 3 | 0x0004, 0x0020, 0x0800 |

Read as keeper, then outfield lines in bit order back to front, and columns in
bit order left to right, that is **3-4-3 with no striker** - the strikerless
shape on the user's tactics screen. The column bit is an ordering, not a
coordinate: a three-man line uses bits 2, 5, 11 and a four-man line uses bits
2, 6, 7, 11, which is not symmetric as a position but is correct as a sequence.

## What is not proven, and why it was left alone

Bytes `+0x2d` and `+0x2f` are stable and structured but undecoded.

- `+0x2d` spans 1..7. FM has roughly ninety roles, so this cannot be a role id
  on its own.
- The two eleven-slot creators share a formation and differ at `+0x2d` by
  exactly +1 in the back three and the midfield four, and not at all in the
  front three or in goal.
- `+0x2f` is 1 for the rightmost player in each line and for the keeper, which
  is suggestive of a side flag but breaks on the keeper.

Every mapping that fitted some of the data contradicted the rest. A guessed
role name would have gone straight into the UI beside real memory reads, which
is the worst possible outcome, so the bytes are reported raw and the UI says
the role names are configuration.

The experiment that settles it takes two minutes with the game open: change one
player's role on the tactics screen, re-run `agent/done/job82_slots.py`, and
diff the slot. Then do the same for a duty.

## Other creators in the same array

Celtic has eight. Two are the eleven-slot 3-4-3s above. The rest decode to 6, 9,
10 and 14 slots, which are not legal formations - they are most likely partially
initialised or freed blocks in the same heap segment, since their pointers land
in the same 0x2b5b528xxxx neighbourhood. `tactic.py` therefore only trusts a
creator with exactly eleven slots and exactly one keeper.
