# Mapping Player Attributes from FM26 Memory — What We Have Learned

> **Historical FM26 research.** This note describes the early scanner. For the current FM27 build checks, observed player fields and validation limits, see [Rosebot’s FM27 research](../docs/fm27_upgrade.md). The FM27 companion consumes Rosebot shortlist snapshots as described in [The Next roadmap](ROADMAP.md).

This document records what the Rose project has actually established about locating and
reading Football Manager 2026 (FM26) player attributes out of the game's process memory.

It deliberately separates three things:

- **Confirmed** — proven by working code or captured scan artifacts in this repo.
- **Inferred** — strongly implied by FM's design or our tooling, but not yet verified against FM26.
- **Not yet known** — open problems we still have to solve.

> Status as of this writing: we have a working, self-contained memory **scanner**, but we have
> **not yet pinned a single confirmed player-attribute address**. `RoseAI/data/offsets/` is empty
> and `fm_offsets.json` does not exist yet. Everything below reflects that honestly.

---

## 1. The big picture of how attribute mapping works

We read FM26's memory the same way Cheat Engine does: find a known value, change it in-game,
and re-scan to narrow down which address holds it. There is no magic table of offsets — every
attribute address has to be *discovered*, and (because of ASLR) re-anchored relative to a module
base or a pointer chain so it survives restarts.

The pipeline we are building toward:

```
1. attach     -> find FM process, record PID + module base
2. scan V     -> find every address currently holding value V (e.g. an attribute = 14)
3. change V   -> change that attribute in-game (train it, edit it, etc.)
4. filter V'  -> keep only addresses that changed to the new value
5. repeat 3-4 -> until a single address remains
6. validate   -> cross-check that address against an FM HTML export (ground truth)
7. save       -> persist as an offset (ideally as a pointer chain, not a raw address)
```

Steps 1–5 are **implemented and working**. Steps 6–7 exist as code paths but have not been
exercised against a real discovered attribute yet.

---

## 2. What we know about how FM stores attribute values

### Confirmed by our tooling

- **Values are little-endian integers.** The scanner converts every search value with
  `value.to_bytes(width, "little")` (`scanner.py`), and the inspector decodes neighbors with
  `int.from_bytes(chunk, "little")` (`types.py:InspectWindow`). So any multi-byte field we read
  must be interpreted little-endian.
- **We scan at 1, 2, or 4-byte widths.** The CLI `--width` flag and `CandidateSet.width` only
  support these. Our most recent real scan used **width 1** (single byte).

### Inferred (FM franchise conventions, not yet verified in FM26 memory)

- **Visible technical/mental/physical attributes are on a 1–20 scale.** This is why
  `html_parser.py` only keeps cells that parse as integers — it assumes attribute columns are
  small integers. A 1–20 value fits comfortably in a **single byte**, which is consistent with
  our width-1 scans.
- **CA / PA (Current / Potential Ability) use a 0–200 scale.** That exceeds one byte, so if we
  go after CA/PA we should expect **2-byte** values.
- **Age (~15–50), Fitness/Condition (0–100), Morale (0–100)** are small integers, likely 1 byte.
- **Market value** is a large integer — expect **4 bytes** (or wider).

> Caution: the 1–20 / 0–200 split is the historical FM model. We have not confirmed FM26 keeps
> attributes in this exact encoding in memory (it may store them scaled, packed, or offset from a
> baseline). Treat the byte widths above as *starting hypotheses for the first scan*, not facts.

---

## 3. The one concrete memory artifact we have

The only captured scan in the repo is `.scan_state.json` at the repo root. It is a raw,
un-narrowed first scan — useful mainly as a record of what an initial scan looks like:

```json
{
  "value": 16,
  "width": 1,
  "addresses": [ "0xf10e9fe909", "0xf10edff4a8", "0x298058831e2", ... ],
  "scan_time": "2026-03-10T07:15:48...",
  "pid": 2120,
  "fm_base": "0x7ff685520000",
  "region_count": 2671
}
```

What this tells us:

- Searching for the byte value **16** returned **~1561 candidate addresses** across **2671**
  readable memory regions. This is expected — a single byte value of 16 appears everywhere in
  memory, which is exactly why the **filter step (change-and-rescan) is mandatory** to find the
  real attribute. A first scan alone is useless for identification.
- The FM process base for that session was `0x7ff685520000` — a 64-bit ASLR address. **It will be
  different every launch**, which is the whole reason we cannot save raw addresses long-term.
- Heap addresses (e.g. `0x29805883...`) are in a different, also-randomized region from the module
  base. Player objects almost certainly live on the heap, reachable only via a pointer chain from
  a stable module-relative pointer.

We have **not** carried this scan through to a single filtered address, so address `16` here is
not tied to any attribute. It is just a snapshot of step 2.

---

## 4. How the scanner finds and reads memory (the mechanics we proved out)

These are the implemented, working mechanics in `RoseAI/src/rose_scanner/`:

| Concern | How it works | File |
|---|---|---|
| Find FM | Matches process names `fm.exe`, `fm2026.exe`, `footballmanager2026.exe` via `psutil` | `process.py` |
| Open handle | `PROCESS_VM_READ \| PROCESS_QUERY_INFORMATION` (requires admin) | `process.py` / `winapi.py` |
| Module base | `EnumProcessModulesEx` + `GetModuleBaseNameW` | `process.py` |
| Enumerate memory | Walk address space with `VirtualQueryEx`, keep `MEM_COMMIT` + readable pages | `regions.py` |
| Read memory | `ReadProcessMemory`, with page-by-page (4 KB) fallback on partial-read failures | `regions.py` / `winapi.py` |
| Scan | Search each region's bytes for the little-endian value; 1-byte uses fast `buffer.find()` | `scanner.py` |
| Filter | Re-read each prior candidate, keep those now equal to the new value | `scanner.py` |
| Inspect | Hex dump + multi-width integer view around an address (to eyeball struct layout) | `types.py:InspectWindow` |

Readable pages are defined as anything with these protections (excluding `PAGE_NOACCESS` /
`PAGE_GUARD`):

```
PAGE_READONLY | PAGE_READWRITE | PAGE_WRITECOPY |
PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY
```

The `inspect` command is our most important *discovery* tool once a candidate is narrowed: it
dumps the bytes around an address at multiple widths, which is how we will eventually read off the
**layout of a player struct** — adjacent attributes should appear as a run of small integers.

---

## 5. Ground-truth validation via FM HTML export

FM can export a squad/shortlist as an HTML table. `html_parser.py` parses it into `Player`
objects so we can check a discovered memory value against a known-correct number.

Important detail about what the parser actually does (it is **generic**, not hardcoded):

- It reads the **first table** in the HTML.
- Row 0 is treated as **headers** — so attribute names come *from the export itself*, whatever FM
  labels its columns. We do **not** maintain our own list of attribute names in code.
- Column 0 of each row is the **player name**; every remaining cell that parses as an integer is
  stored in `Player.attributes[header]`.
- Non-numeric cells are dropped (the `int(val)` guard) — this is also our implicit assumption that
  attributes are integers.

So the authoritative source of "what attributes exist and what they're called" is **the FM export
headers**, not anything we've enumerated in source. We have not yet captured a real export into
`RoseAI/data/exports/`, so we do not yet have a confirmed FM26 attribute name list in the repo.

This parser is implemented but **not yet wired into the scan workflow** — matching memory values
to export values is still a manual step.

---

## 6. How we plan to make addresses survive restarts

Raw addresses are throwaway (ASLR). The data model already anticipates the durable form:

```python
@dataclass
class PointerChain:
    base_module: str      # e.g. "fm.exe"
    offsets: list[int]    # walk: base + o0, deref, + o1, deref, ...

@dataclass
class OffsetEntry:
    name: str             # e.g. "Haaland/Pace"
    address: str          # hex string (session-specific)
    width: int            # 1 | 2 | 4
    last_value: int
    game_version: str     # so offsets can be keyed per FM patch
    pointer_chain: Optional[PointerChain] = None
```

The intent (`types.py`, `offsets.py`):

- An attribute is identified as a **pointer chain** from a stable module-relative base down to the
  player object on the heap, plus a final field offset.
- Offsets are **versioned** (`game_version`) because FM patches will shift struct layouts.

**Status:** the data structures exist; automated pointer-chain *discovery* does not. Today an
`OffsetEntry` can only be saved as a raw `address`, which is good for a single session but not
across restarts.

---

## 7. What is still unknown (the real open problems)

Nothing below is solved yet:

1. **No confirmed attribute address.** We have never carried a scan all the way to a single
   verified attribute. `fm_offsets.json` does not exist.
2. **Player struct layout is unknown.** We don't know the base of player objects, the field order,
   or the offset of any individual attribute within a player.
3. **Encoding is unconfirmed.** Whether FM26 stores attributes as plain 1–20 bytes, scaled,
   packed into bitfields, or offset from a baseline is untested.
4. **No pointer chain has been found.** We cannot yet get from a stable anchor to a player on the
   heap, so we cannot persist anything across restarts.
5. **Squad/roster structure is unknown.** Whether players are an array, a list, or pointer table
   is undetermined.
6. **Export-to-memory matching is manual.** The validator isn't connected to the scanner.

---

## 8. Recommended next experiment (concrete)

To turn this from "scanner that works" into "first confirmed attribute":

1. `rose-scanner attach` — confirm PID + base.
2. Pick a player and a single visible attribute with a known value (read it off the FM UI).
3. `rose-scanner scan <value> --width 1` — initial scan.
4. Change that attribute in-game (training, editor, or a feature that nudges it), then
   `rose-scanner filter <new_value>`. Repeat until a handful of addresses remain.
5. `rose-scanner inspect <address>` on each survivor — the correct one should sit inside a run of
   other small integers (its neighbouring attributes). That run is the **player struct**, and it
   is the single most valuable thing to capture, because it reveals the relative offsets of *many*
   attributes at once.
6. Export the same squad to HTML, run `parse_fm_export`, and confirm the bytes match the export.
7. `rose-scanner save "<Player>/<Attribute>" <address> --width 1`, then record the surrounding
   layout (neighbour offsets) in this doc.

The first time we complete step 5 and see a contiguous block of attributes, this document should
be updated with the **actual struct layout and offsets** — that is the knowledge we are missing.

---

## 9. Quick reference — files that hold this knowledge

- `RoseAI/src/rose_scanner/scanner.py` — scan/filter logic (little-endian, widths 1/2/4)
- `RoseAI/src/rose_scanner/types.py` — `OffsetEntry`, `PointerChain`, `InspectWindow` layout view
- `RoseAI/src/rose_scanner/html_parser.py` — FM HTML export -> `Player.attributes` (ground truth)
- `RoseAI/src/rose_scanner/regions.py` / `winapi.py` — memory enumeration + Windows API reads
- `.scan_state.json` — the only captured scan so far (value 16, width 1, ~1561 candidates)
- `RoseAI/data/offsets/` — empty; will hold `fm_offsets.json` once we confirm an offset
- `docs/roadmap_foundation.md` — the planned discovery/automation tasks (pattern recognition,
  pointer-chain discovery, AOB signatures, validation)
