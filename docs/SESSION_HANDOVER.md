# Where we got to, and what to do next

This handover records the historical FM26 implementation. For the current FM27 score and selection policy, see [community positional Meta](matchlab_ratings.md).

Updated September 2026, after the session that added manager mode, auto-detection
and the tactic reader. Read `CLAUDE.md` first for the technical state; this file
is the narrative.

## What exists and works

Rose-bot reads Football Manager 26's memory live and manages a club with it.
Launch with `Start-Rose.bat`, press Attach, wait about fifteen seconds.

It reads, for every player in the save: names (first, surname, and FM's display
name), all 54 attributes at 1-100 resolution, 15 position ratings, current and
potential ability, reputation, height, date of birth, weekly wage, contract
expiry, transfer value, club, and the club's league. It also reads every human
manager and the club each one runs, and the in-game date - none of it hardcoded.

**Manager mode.** Rose Bot finds the club run by the manager called "Rose Bot"
on its own, builds a depth chart two deep in its shape, compares every position
against the rest of the division, and issues instructions: who to bid for, who
to sign as cover, who to loan out and who to sell, with the money each move
frees. The pitch view draws the shape with the first choice and the backup on
every card, in and out of possession.

**The tactic.** The formation is now read out of the game rather than typed in.
`tactic.py` walks `TACTICS_CREATOR_ARRAY` to the club's saved tactics and decodes
the slot grid; Celtic comes back as 3-4-3 with one keeper and no striker, which
is what the tactics screen says. The UI shows a green tick when the game agrees
with the configured shape and a warning when it does not.

## What is still opinion, and clearly labelled as such

- the role weightings in `engine.py:ROLES`
- the role and duty names on the pitch - the bytes are in memory, undecoded
- the bid multipliers, and the depth thresholds in `manager.py`

## What to build next, roughly in order

1. **Decode the role and duty bytes.** Two minutes of experiment beats any
   amount of inference: with the game open, change one player's role on the
   tactics screen, re-run `agent/done/job82_slots.py`, and diff the slot bytes.
   The slot at `+0x2d` and `+0x2f` will move. Repeat for a duty change. That
   turns the last piece of the tactic from configuration into data.

2. **Which of the saved tactics is the active one.** Celtic has eight; two of
   them are eleven-slot 3-4-3s that differ only in the undecoded bytes.
   `db::TEAM` almost certainly holds a pointer or an index to the selected one.

3. **The selected XI.** If the game stores who is actually picked in each slot,
   Rose Bot can compare its depth chart against the manager's real team sheet -
   and that also decodes the roles for free, by seeing which player sits where.

4. **Asking price.** Still open. Value is read; the price a club will accept is
   computed by FM, not stored, as far as four searches can tell. Needs a player
   who is genuinely transfer-listed to test against.

5. **The opponent itself.** Everything so far is the sensing and judging layer.
   The original goal was an AI that plays against you.

## Performance

Attach is 19.9 seconds (it was 62.8). The whole story is in `CLAUDE.md` under
"Attach cost". The short version: sweeping the heap costs ~10.5s for the first
needle and ~7.6s for each one after, so scan once for everything, and derive a
value from records you have already read rather than scanning for it.

## Recruitment policy, as of the latest session

Rose Bot shops for ability per pound rather than ability, and prefers players
who are still getting better. Two lists come out of it: the slot targets (fix
the weaknesses) and the bargains (best value in the game for this shape, whether
or not the position is a weakness). Loans are now strictly 22-and-under with at
least 20% of their potential unrealised; everyone else outside the top two is a
sale. `CLAUDE.md` has the formulas.

The change is visible in what it recommends. To fix the same centre-back slot it
went from Jhon Lucumi at 27 for 11.1M to Kanta Doi at 20 for 1.7M - 124 now, 159
potential, growing to about 140.

## Things worth not forgetting

- The user is a visual learner and asked for a UI early. Show, do not describe.
- He has caught several errors by asking simple questions ("is Ctrl+P defo the
  same in FM26?", "why can Genie Scout do this in one button?", "maybe try a few
  more players?"). Every time he was right. Take that kind of question seriously
  and go and check rather than defending the existing answer.
- Genie Scout (`gsg/`) runs on the same save and is the best cross-check
  available for any value read from memory.
- Be explicit about which claims are read from memory and which are inference.
  The UI carries a caveat card and a formation provenance line doing exactly
  this; keep that habit. A guessed role name would have been worse than an
  admitted gap.
- Ranking players on role score alone is wrong. It put a 135-ability left-back
  behind a 122-ability centre-back. Ability is the measure of a footballer;
  positional familiarity discounts it; the role profile is only the tiebreak.
- FM only loads full attributes for the leagues the save selected. Everyone else
  has ability and potential but blank attributes and scores about 2/20 in every
  role. Filter them out of recommendations or Rose Bot will confidently suggest
  a player it cannot judge.
