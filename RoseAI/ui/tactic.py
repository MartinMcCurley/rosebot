"""Reading the formation out of FM26's memory.

Chain, all found through RTTI (see agent/done/job80-82):

    TACTICS_CREATOR_ARRAY   (vtable rva 0x4590e48)
      +0x20 begin  +0x28 end  +0x30 cap   vector<TACTICS_CREATOR*>
      +0x40 db::TEAM                       the club this belongs to

    TACTICS_CREATOR         (no RTTI of its own - not polymorphic)
      +0x08 begin  +0x10 end  +0x18 cap   vector<SLOT*>

    SLOT                    48 bytes, allocated 0x40 apart
      +0x28 u16 column mask     one bit set; bit order = left to right
      +0x2a u16 line mask       0x20 = keeper, then bit order = back to front
      +0x2c u8  a               constant 0x02 in the tactics we have seen
      +0x2d u8  b               1..7, varies per slot and per saved tactic
      +0x2e u8  c               constant 0x01
      +0x2f u8  d               0 or 1

What is proven: the club link, the number of saved tactics, and the grid.

ACTIVE TACTIC SELECTION IS NOT DECODED. Earlier FM26 pointer searches did not
find a selector in the inspected arrays, team or club fields. That does not prove
there is no selector elsewhere. FM27 also has TACTICS_MANAGER and edit-session
objects; no reliable link from those to the current two-phase tactic has yet
been established. Keep these saved candidates labelled as inferred. Explicit
phase configurations are handled separately by tactic_config.py.

WHICH LINE IS WHICH. The line mask is not a spatial ordering: the keeper is
0x20, which sits between two outfield bits. Across every tactic at two human
clubs, outfield play uses exactly three line bits - 2, 3 and 6 - and ascending
bit order is back to front. That is confirmed by a 5-1-3, where the five sit on
bit 2 and the three on bit 6, and it is consistent with every other shape read.
So bands are ordered, but the absolute stratum a band represents is inferred
from its place in the order, not read.

The column mask has one bit set, values seen are 0 and 2..11, and bit 0 is the
centre - a line with one player in it always uses it, and so does the keeper.
Beyond that the encoding is not linear and has not been cracked: a back three
is {2,5,11}, a back four {2,6,7,11}, a back five either {2,6,7,10,11} or
{3,4,6,7,11}. Ascending bit order does run left to right, which is all the
drawing and the position derivation actually need.

What is NOT decoded: bytes a, b and d. b runs 1..7, rises towards the
opposition goal and differs between two saved copies of the same shape, which
is the signature of individual mentality rather than of a role - but that is a
reading, not a proof, so nothing is inferred from it.
"""

from __future__ import annotations

import ctypes
from ctypes import byref, sizeof

import fm26

# Offsets live in fm26.py, which is the single source of truth for anything
# read out of the game. Aliased here only for readability.
VT_RVA = fm26.TACTICS_ARRAY_VT_RVA
OFF_VEC = fm26.OFF_TA_VEC
OFF_TEAM = fm26.OFF_TA_TEAM
SLOT_SIZE = fm26.TACTIC_SLOT_SIZE
OFF_S_COL = fm26.OFF_TS_COL
OFF_S_LINE = fm26.OFF_TS_LINE
OFF_S_A = fm26.OFF_TS_A
OFF_S_B = fm26.OFF_TS_B
OFF_S_C = fm26.OFF_TS_C
OFF_S_D = fm26.OFF_TS_D
GK_LINE = fm26.TACTIC_GK_LINE
VALID = lambda a: 0x10000000000 < a < 0x7FF000000000


def _bit(mask):
    return mask.bit_length() - 1 if mask else -1


_ARRAY_CACHE = {}          # (pid, loaded_at) -> {team: [...]}


def read_arrays(rose):
    """Every TACTICS_CREATOR_ARRAY in the process, keyed by the team it belongs to.

    This costs a full pass over the game's heap - about ten seconds - so it is
    cached for the life of one attach. Tactics can change inside a session, but
    the ARRAY addresses do not move, and the slots are re-read from those
    addresses on every call, so a change of formation is still picked up.
    Pressing Re-read memory clears the cache along with everything else.
    """
    h = rose.handle
    base = rose.module_base
    if not h or not base:
        return {}
    # Keyed on the sweep, not on loaded_at: a refresh re-reads the records but
    # does not move the tactics arrays, and re-scanning the heap for them would
    # cost more than the refresh it is part of. read_creator re-reads the slots
    # from these addresses on every call, so a changed formation is still seen.
    key = (rose.pid, getattr(rose, "sweep_id", rose.loaded_at))
    if key in _ARRAY_CACHE:
        return _ARRAY_CACHE[key]
    if not rose.build:
        return {}
    vt = base + rose.build.tactics_vtable
    hits = rose.scan(vt.to_bytes(8, "little"))
    out = {}
    for a in hits:
        team = rose.u64(a + OFF_TEAM)
        if not VALID(team):
            continue
        beg, end = rose.u64(a + OFF_VEC), rose.u64(a + OFF_VEC + 8)
        n = (end - beg) // 8 if end > beg and (end - beg) < 8192 else 0
        creators = []
        for k in range(n):
            c = rose.u64(beg + k * 8)
            if VALID(c):
                creators.append(c)
        out.setdefault(team, []).append({"addr": a, "creators": creators})
    _ARRAY_CACHE.clear()               # only ever keep the current attach
    _ARRAY_CACHE[key] = out
    return out


def read_creator(rose, creator):
    """The slot list of one saved tactic."""
    b, e = rose.u64(creator + 8), rose.u64(creator + 0x10)
    if not (VALID(b) and e > b and (e - b) <= 8192):
        return []
    slots = []
    for k in range((e - b) // 8):
        s = rose.u64(b + k * 8)
        if not VALID(s):
            continue
        d = rose.read_at(s, SLOT_SIZE)
        if len(d) < SLOT_SIZE:
            continue
        slots.append({
            "addr": s,
            "col": int.from_bytes(d[OFF_S_COL:OFF_S_COL + 2], "little"),
            "line": int.from_bytes(d[OFF_S_LINE:OFF_S_LINE + 2], "little"),
            "a": d[OFF_S_A], "b": d[OFF_S_B], "c": d[OFF_S_C], "d": d[OFF_S_D],
        })
    return slots


def layout(slots):
    """Turn the grid into something you can draw, and name the shape.

    Lines back to front by bit order, keeper first; columns left to right by
    bit order. Positions are spread evenly across each line, because the column
    bit is an ordering, not a coordinate.
    """
    if not slots:
        return None
    keeper = [s for s in slots if s["line"] == GK_LINE]
    outfield = [s for s in slots if s["line"] != GK_LINE]
    lines = sorted({s["line"] for s in outfield}, key=_bit)
    if not lines:
        return None
    n_lines = len(lines)
    placed = []
    for li, ln in enumerate(lines):
        row = sorted([s for s in outfield if s["line"] == ln], key=lambda s: _bit(s["col"]))
        n = len(row)
        y = 22 + (58.0 * li / max(1, n_lines - 1)) if n_lines > 1 else 45
        for i, s in enumerate(row):
            x = 50 + (i - (n - 1) / 2.0) * (78.0 / max(n, 2))
            placed.append({**s, "x": round(x, 1), "y": round(y, 1),
                           "line_index": li, "col_index": i, "line_size": n})
    for s in keeper:
        placed.append({**s, "x": 50.0, "y": 6.0, "line_index": -1,
                       "col_index": 0, "line_size": 1})
    counts = [sum(1 for s in outfield if s["line"] == ln) for ln in lines]
    return {
        "slots": placed,
        "keepers": len(keeper),
        "outfield": len(outfield),
        "lines": counts,
        "name": "-".join(str(c) for c in counts),
        "strikerless": counts[-1] >= 3 if counts else False,
    }


def for_team(rose, team_addr):
    """Every tactic saved by this club, best-first (a full 11 comes first)."""
    arrays = read_arrays(rose)
    entries = arrays.get(team_addr) or []
    out = []
    for ent in entries:
        for i, c in enumerate(ent["creators"]):
            slots = read_creator(rose, c)
            lay = layout(slots)
            if not lay:
                continue
            out.append({
                "index": i, "addr": "0x%x" % c,
                "array": "0x%x" % ent["addr"],
                "count": len(slots),
                "name": lay["name"], "lines": lay["lines"],
                "keepers": lay["keepers"], "strikerless": lay["strikerless"],
                "slots": lay["slots"],
                "raw": [{"col": s["col"], "line": s["line"], "a": s["a"],
                         "b": s["b"], "c": s["c"], "d": s["d"]} for s in slots],
            })
    # a real tactic is eleven players with exactly one keeper
    out.sort(key=lambda t: (0 if (t["count"] == 11 and t["keepers"] == 1) else 1,
                            t["index"]))
    return out


# ------------------------------------------------------- shape matching
def config_shape(shape):
    """The line sizes of a configured SHAPE, keeper excluded, back to front."""
    outfield = [s for s in shape if s[3] != ["GK"]]
    ys = sorted({s[6] for s in outfield})
    lines, seen = [], []
    for y in ys:
        row = [s for s in outfield if s[6] == y]
        merged = False
        for grp in lines:
            if abs(grp[0][6] - y) <= 15:         # same band of the pitch
                grp.extend(row)
                merged = True
                break
        if not merged:
            lines.append(list(row))
    for grp in lines:
        grp.sort(key=lambda s: s[5])
    return lines


def match_shape(tac, shape):
    """Line up a memory-read formation with Rose Bot's configured shape.

    Both are ordered back to front then left to right, so when the line sizes
    agree the slots correspond one for one, and the configured slot ids can be
    put onto positions that came out of the game.
    """
    if not tac:
        return None
    mem_out = sorted([s for s in tac["slots"] if s["line_index"] >= 0],
                     key=lambda s: (s["line_index"], s["col_index"]))
    mem_gk = [s for s in tac["slots"] if s["line_index"] < 0]
    cfg_lines = config_shape(shape)
    cfg_gk = [s for s in shape if s[3] == ["GK"]]
    if [len(g) for g in cfg_lines] != tac["lines"] or len(cfg_gk) != len(mem_gk):
        return None
    pairs = []
    for m, s in zip(mem_gk, cfg_gk):
        pairs.append(_pair(s, m))
    flat = [s for grp in cfg_lines for s in grp]
    for m, s in zip(mem_out, flat):
        pairs.append(_pair(s, m))
    return pairs


def _pair(cfg, mem):
    return {"slot": cfg[0], "in_poss": cfg[1], "out_poss": cfg[2], "role": cfg[4],
            "mem_x": mem["x"], "mem_y": mem["y"],
            "col": mem["col"], "line": mem["line"],
            "a": mem["a"], "b": mem["b"], "c": mem["c"], "d": mem["d"]}


def verify(rose, team_addr, shape, tactic_addr=None):
    """What the game says the formation is, against what Rose Bot was told.

    Returns None when nothing readable was found, so the caller can fall back
    on the configured shape and say so.
    """
    tacs = for_team(rose, team_addr)
    real = [t for t in tacs if t["count"] == 11 and t["keepers"] == 1]
    if tactic_addr is not None:
        real = [t for t in real if t["addr"] == tactic_addr]
    if not real:
        return {"read": False, "saved": len(tacs),
                "note": "no eleven-player tactic found in memory"}
    t = real[0]
    cfg_lines = config_shape(shape)
    cfg_name = "-".join(str(len(g)) for g in cfg_lines)
    pairs = match_shape(t, shape)
    return {
        "read": True,
        "saved": len(tacs),
        "eleven": len(real),
        "addr": t["addr"],
        "memory_shape": t["name"],
        "config_shape": cfg_name,
        "match": t["name"] == cfg_name,
        "strikerless": t["strikerless"],
        "slots": pairs or [],
        "note": ("formation read from memory and it matches your shape"
                 if t["name"] == cfg_name else
                 "the game says %s, Rose Bot is set up for %s" % (t["name"], cfg_name)),
    }


# --------------------------------------------------- deriving the shape
# Until now manager.SHAPE was a hand-written constant: Celtic's strikerless
# 3-4-3, typed in from the tactics screen. That was fine while Rose Bot only
# ever ran Celtic. It is wrong the moment the save changes - Arsenal was being
# analysed against Celtic's shape - and it will be wrong again next time. So
# derive the shape from the tactic in memory instead, and keep the constant
# only as a fallback for when nothing readable is found.
#
# The band a slot sits in comes from its place in the line order (back to
# front), not from an absolute stratum, because the stratum is not decoded. The
# channel comes from the column order within the band. Both are orderings we
# have evidence for; neither is a guess about what a bit means.

# Which FM positions a slot of each kind can be filled from, best first. A
# wing-back is coverable by a full-back or a winger and vice versa, which is
# what stops a shape with no natural WBL reporting an empty slot.
COVERS = {
    "GK":  ["GK"],
    "DL":  ["DL", "WBL", "DC"],
    "DC":  ["DC"],
    "DR":  ["DR", "WBR", "DC"],
    "WBL": ["WBL", "DL", "ML"],
    "WBR": ["WBR", "DR", "MR"],
    "DM":  ["DM", "MC"],
    "ML":  ["ML", "AML", "WBL"],
    "MC":  ["MC", "DM", "AMC"],
    "MR":  ["MR", "AMR", "WBR"],
    "AML": ["AML", "ML", "AMC"],
    "AMC": ["AMC", "MC", "ST"],
    "AMR": ["AMR", "MR", "AMC"],
    "ST":  ["ST", "AMC"],
}
# A readable label for the pitch card, and the default role name. Role names
# are cosmetic now - the meta score is scored on the position, not the role.
LABEL = {"GK": "GK", "DL": "FB", "DR": "FB", "DC": "CB", "WBL": "WB", "WBR": "WB",
         "DM": "DM", "ML": "W", "MR": "W", "MC": "CM", "AML": "IF", "AMR": "IF",
         "AMC": "AM", "ST": "ST"}
ROLE = {"GK": "Sweeper keeper", "DL": "Winger", "DR": "Winger", "DC": "Ball-playing CB",
        "WBL": "Winger", "WBR": "Winger", "DM": "Deep playmaker", "ML": "Winger",
        "MR": "Winger", "MC": "Box-to-box", "AML": "Winger", "AMR": "Winger",
        "AMC": "Advanced forward", "ST": "Advanced forward"}


def _channels(n):
    """Left-to-right channel names for a band of n players."""
    if n <= 0:
        return []
    if n == 1:
        return ["C"]
    if n == 2:
        return ["L", "R"]
    return ["L"] + ["C"] * (n - 2) + ["R"]


def _band_positions(band_index, band_count, size):
    """FM position codes for one band, left to right.

    band_index is 0 for the deepest outfield band. With three bands the middle
    one is midfield; with four, the two middle bands are a holding band and an
    attacking band, which is how FM's own creator lays out a 4-2-3-1.
    """
    last = band_count - 1
    ch = _channels(size)
    if band_index == 0:
        # The back line does not follow the plain left/centre/right rule. In FM a
        # back three is three centre-backs, not a full-back either side - reading
        # it as DL/DC/DR put Arsenal's 3-4-3 out with two full-backs and one
        # centre-half. Full-backs only appear once the line is four wide.
        if size <= 3:
            return ["DC"] * size
        return ["DL"] + ["DC"] * (size - 2) + ["DR"]
    if band_index == last:                                # the front line
        if size == 1:
            return ["ST"]
        if size == 2:
            return ["ST", "ST"]
        return [{"L": "AML", "C": "ST", "R": "AMR"}[c] for c in ch]
    if band_count >= 4 and band_index == 1:               # holding band
        return [{"L": "WBL", "C": "DM", "R": "WBR"}[c] for c in ch]
    if band_count >= 4 and band_index == last - 1:        # attacking band
        return [{"L": "AML", "C": "AMC", "R": "AMR"}[c] for c in ch]
    return [{"L": "ML", "C": "MC", "R": "MR"}[c] for c in ch]  # midfield


def derive_shape(tac):
    """Turn a memory-read tactic into the tuple list manager.SHAPE expects.

    Returns None unless it is a real eleven with one keeper, because a
    half-filled creator would produce a squad analysis against a shape nobody
    plays.
    """
    if not tac or tac.get("count") != 11 or tac.get("keepers") != 1:
        return None
    slots = tac["slots"]
    bands = sorted({s["line_index"] for s in slots if s["line_index"] >= 0})
    out, seen = [], {}
    for s in sorted(slots, key=lambda s: (s["line_index"], s["col_index"])):
        if s["line_index"] < 0:
            code = "GK"
        else:
            row = [x for x in slots if x["line_index"] == s["line_index"]]
            codes = _band_positions(bands.index(s["line_index"]), len(bands), len(row))
            code = codes[s["col_index"]]
        seen[code] = seen.get(code, 0) + 1
        sid = code if seen[code] == 1 else "%s%d" % (code, seen[code])
        # Out of possession everything drops about a fifth of the pitch, which
        # is what the two phases on the pitch view are showing. It is a drawing
        # convention, not something read from the game.
        y_op = max(6.0, s["y"] - (0 if code == "GK" else 12.0))
        out.append((sid, LABEL[code], LABEL[code], list(COVERS[code]), ROLE[code],
                    s["x"], s["y"], s["x"], y_op))
    # A shape with two players sharing an id would break the depth chart.
    ids = [t[0] for t in out]
    if len(set(ids)) != len(ids) or len(out) != 11:
        return None
    return out


def rank_tactics(rose, team_addr, squad, score, *, include_shape=False):
    """Every saved tactic, with the eleven-player ones scored against the squad.

    FM does not record which tactic is selected (see the module docstring), so
    the best available answer is: of the shapes this club has actually saved,
    which one do its players fit best. `score(shape)` is supplied by the caller
    so this module does not have to know anything about rating players.
    """
    out = []
    for t in for_team(rose, team_addr):
        shape = derive_shape(t)
        entry = {"index": t["index"], "addr": t["addr"], "name": t["name"],
                 "count": t["count"], "keepers": t["keepers"],
                 "usable": shape is not None,
                 "slots": [s[0] for s in shape] if shape else [],
                 "fit": None}
        if shape:
            if include_shape:
                entry["shape"] = shape
            try:
                entry["fit"] = score(shape)
            except Exception:
                entry["fit"] = None
        out.append(entry)
    out.sort(key=lambda e: (0 if e["usable"] else 1, -(e["fit"] or 0), e["index"]))
    return out
