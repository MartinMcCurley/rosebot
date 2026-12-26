# rosebot

An AI manager and opponent for **Football Manager 26 and 27**, built on reading the
running game's memory directly. No exports, no OCR, no screen scraping: Rose Bot
attaches to `fm.exe`, walks the heap, and reads every player in the save in about
thirty seconds — then updates in under three.

FM27 support is experimental and currently targets Windows Steam builds
**27.0.0+2486695**, **27.0.1+2494687**, **27.0.1+2503222**, **27.1.0+2505117**,
**27.1.1+2511875**, **27.2.0+2531741** and **27.2.1+2536568**. Attach checks
the game build and its record types before decoding players. The 27.2.1
Rangers save loaded 153,181 players and 88 club staff across all squads.
See [staff and coaching](docs/desktop_and_staff.md) for live recruitment lists.
Update performs a full population scan when the live calendar changes day.
The active tactic and its roles are not automatically decoded.
Rangers' 2-2-2-1-3 has an explicit two-phase configuration, editable with
**Edit phase positions** and stored in `tactics/fm27_rangers_22213.json`. Change it when
changing tactics in FM. See [FM27 evidence and research](docs/fm27_upgrade.md).

## What it can read

All 124,000 player records in a loaded save: names, all 54 visible attributes at
the stored 1–100 resolution the UI rounds away, all 13 hidden attributes,
positions, current and potential ability, reputation, date of birth, transfer
value, wage, contract expiry, and club. Plus the in-game date, every human
manager and the club each one runs, the club's transfer and wage budgets, and the
formation of every saved tactic.

Player objects are located using RTTI. `game_plugin.dll` ships with its MSVC
RTTI intact, so SI's own class names are readable, and a class name leads to a
vtable, and a vtable leads to every live instance of that class. `CLAUDE.md` has
the full derivation and every offset.

## What it does with it

Rose Bot takes a club and its configured or saved formation, picks a
depth chart three deep — first choice, backup, and the young player who is the
future of that position — and says what to buy, sell and loan, priced against the
money the club actually has.

RoseBot uses the 23 November community positional Meta model. The full pooled profiles
and verified outfield response curves are in `weights/`. Required attributes must
be readable. This index supplies positional world ranks, the quality component of
general scouting and the baseline for tactical selection.
See [the model and its evidence](docs/matchlab_ratings.md).

The **Experiments** workspace tests those recommendations with a local native
FM Tactics Lab engine: two-phase tactic imports, paired XI comparisons,
attribute and familiarity sweeps, and replacement-player trials. Inputs and
seeds are frozen, results persist across interruptions, and evidence includes
validation uncertainty. Research comparisons do not change the default ratings.
See [setup, controls and current save-reader limitations](docs/experiments.md).

The best eligible player in the loaded save scores **99 Meta** at each position.
RoseBot divides a player's weighted attribute score by the leader's score, then
multiplies by 99. Potential Meta uses the same current leader and can exceed 99.
Search prefers the highest Meta among natural positions (20 familiarity), with
an established outfield position (15+) as fallback. Selecting a position in
Search shows that position's rating. Tactical ratings use the eligible leader
for that slot's roles, familiarity and foot rules. Session development uses the
underlying attribute index so a change of leader cannot look like player growth.

The Rangers 2-2-2-1-3 rates all eleven slots using the published FM27 attribute groups for their in-possession roles. The outfield slots ignore positional familiarity and keep the corresponding foot requirement at DCL, DCR, ML and MR. Goalkeeper requires a natural keeper. [Weights, sources and limitations](docs/matchlab_ratings.md)
On the Tactics pitch, choose **Best role per player** to see individual fits, or drag a player onto a slot to preview its Meta and pin the assignment.
For the older Rangers and current Billericay 2-4-1-3, every slot rates the in-possession role’s key attributes
at full weight and its preferred attributes at half weight. Other attributes
contribute zero. Both clubs use these selection preferences. Search and Shortlist
can rank players for any slot and show Position Meta alongside Role Meta.
DCL and WBL require a left-footed player.
DCR and WBR require a right-footed player. Equal foot ratings qualify on either
side. RoseBot assigns the XI and then
its backups by these scores. The minimum outfield IP familiarity is a
selection preference (default 15/20). Goalkeepers must be natural. Both phase
familiarities are shown, with an OOP suitability warning when appropriate.
World rankings compare the eligible population in the loaded save.

The workspace provides an overview, squad decisions, recruitment, saved targets
and comparisons, player search, and real-world session development for Rangers and Celtic. All planned moves share one
fee and wage budget; unknown costs remain unknown and projected departures are
conditional. IP Meta drives every tactical selection. Career decisions and preferences persist
locally. See [workspace models and storage](docs/workspace.md).

The player browser now searches every retained record, with combined ability,
age, fee, wage, contract and attribute ranges, saved searches, custom attribute
columns and paging. Open a profile and choose **Find similar** for a documented
current-attribute comparison. Recruitment score breakdowns, multi-year cost scenarios and quick lists help narrow targets.
Shortlists support Rosebot JSON export/import, and comparisons show attribute
differences against a reference player. See the [scouting guide](docs/scouting.md) and the
[Genie Scout comparison, visual review and research](docs/scouting_product_review.md).

## Layout

```
RoseAI/src/rose_scanner/   the memory layout and the reader
RoseAI/ui/                 the engine, the manager, and the browser UI
agent/                     a folder-watching job runner for memory experiments
agent/done/                every experiment that has been run, in order
docs/                      how each offset was derived, and the roadmap
```

## Running it

Start Football Manager, load a save, then run `Start-Rose.bat`. The UI opens in
its own desktop app window. Press **Read game**, then **Update** whenever the game moves on.

For Martin's **Billericay Town** career, open `Start-Billericay.bat`. Its dedicated
window uses port 8767 and defaults to `tactics/fm27_billericay_2413.json`.
The previous 3-3-3-1 remains available in the tactic selector. In both
careers the pitch can show the assigned **starter and backup** together. Choose
**CA / PA** or **Meta / Potential Meta** on either pitch. Both Meta values use
the player's in-possession slot and its role weights. Potential Meta estimates
the score after projected development based on age, CA and PA. Rosebot remembers the display choice across visits.
Click **CA**, **PA**, **Meta** or **pMeta** beside a position to rank its players
highest first. Click the active button again to restore the usual order. Each
tactical slot remembers its own order across both pitches.
Each player appears at one position across the formation. An unfilled backup
shows “No backup”. Switch possession to follow both choices as their slot moves.

The default launcher opens Martin's **No Marty No Party** workspace at **Rangers in FM27**.
Rangers use two BCBs, a DM and a DLP, then left and right midfield wingers behind the free role and the DLF–P–DLF front three. The goalkeeper plays GK. The wingers drop to wing-back out of possession.
Billericay’s 2-4-1-3 uses two BCBs, two AWBs, a DM and a DLP, and a free role behind a DLF–P–DLF
front three. Out of possession the centre-backs play CB, the wing-backs play WB,
both pivots play DM, the AMC plays AM and all three strikers play CFD.
The goalkeeper plays BGK in possession and GK out of possession. In either workspace,
Ctrl+L imports FM's filtered players in Search or its filtered staff in Staff.
Gary's Celtic has a separate watch view. There is no career or managed-club switcher.
Configured two-phase tactics remain editable; they are not decoded from the active FM tactic.

**Sessions** preserves real snapshots for both clubs across your weekly play nights.
Session 1 is **11 November 2026**; start Session 2 when you next play, save snapshots
as needed, and use **Save & finish session** at the end. Track CA, PA headroom,
Match Lab Meta growth, attributes and individual player trajectories. Worldwide players with PA 145+ and staff with PA 170+
are also tracked, with every Rangers/Celtic player and staff member included regardless
of PA. Staff growth requires a newer dated FMSuperScout export. Club filters are searchable. Refreshing
never creates a session. See [session provenance and storage](docs/workspace.md).

Nothing is ever written to the game. Every tool here reads.

## The one thing to read first

`CLAUDE.md`. It carries the offsets, the method, and — just as usefully — the
dead ends, so they are not walked twice.

Rosebot uses men's players only for squad comparisons, world rankings and
recruitment. The November FM27 build includes male free agents using its
verified player flag; older builds exclude records whose category cannot be
verified. `/api/status` reports the retained and excluded population counts.

Compact filter sidebars are available on every tab, with position pitches, ranges,
removable filter tags and saved presets. See [filters](docs/filters.md) and
[desktop launch and staff](docs/desktop_and_staff.md).

Reusable workflow skills are versioned in `skills/` and installed in the user
Codex skills directory: `commit-and-sync-work` and `github-project-board`.
