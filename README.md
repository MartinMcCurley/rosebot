# rosebot

An AI manager and opponent for **Football Manager 26**, built on reading the
running game's memory directly. No exports, no OCR, no screen scraping: Rose Bot
attaches to `fm.exe`, walks the heap, and reads every player in the save in about
thirty seconds — then updates in under three.

## What it can read

All 124,000 player records in a loaded save: names, all 54 visible attributes at
the stored 1–100 resolution the UI rounds away, all 13 hidden attributes,
positions, current and potential ability, reputation, date of birth, transfer
value, wage, contract expiry, and club. Plus the in-game date, every human
manager and the club each one runs, the club's transfer and wage budgets, and the
formation of every saved tactic.

None of it was found by value-scanning. `game_plugin.dll` ships with its MSVC
RTTI intact, so SI's own class names are readable, and a class name leads to a
vtable, and a vtable leads to every live instance of that class. `CLAUDE.md` has
the full derivation and every offset.

## What it does with it

Rose Bot takes a club, works out its shape from the tactic in memory, picks a
depth chart three deep — first choice, backup, and the young player who is the
future of that position — and says what to buy, sell and loan, priced against the
money the club actually has.

Players are rated on a **meta score**: what the FM26 match engine rewards, which
is not what a scout report rewards. Weights come from FM-Arena's testing rather
than opinion, and eight attributes a scout would lead with are weighted zero
because they measure at the noise floor.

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
your browser. Press **Attach**, then **Update** whenever the game moves on.

Nothing is ever written to the game. Every tool here reads.

## The one thing to read first

`CLAUDE.md`. It carries the offsets, the method, and — just as usefully — the
dead ends, so they are not walked twice.
