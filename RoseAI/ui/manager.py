"""Rose Bot manager mode: take a club, find its weaknesses, name the fixes.

The logic mirrors how a manager actually thinks:
  1. what is my shape, and who is first and second choice in every slot of it
  2. how does each slot compare with the clubs I am competing against
  3. where I am behind or thin, who is available who would improve it
  4. everyone outside the top two of a position is either a prospect worth
     loaning out or a wage worth clearing

Squad-depth policy (Martin's rules, September 2026):
  - two players for every position
  - sell anyone outside the top two of his position who has no potential
  - loan out anyone with the potential to make the top two but not the current
    ability to do it yet

Everything numeric here reads from values pulled out of memory. The judgement -
the role weightings, what counts as "potential" - is opinion, and the UI says so.
"""

from __future__ import annotations

import collections
import statistics

import development
import engine
import fm26
import tactic
import tactic_config
import selection
import role_live_stats
import world
from contextvars import ContextVar

_CURRENT_MODEL = ContextVar("rating_model", default="matchlab")

# Rose Bot's shape: strikerless, three at the back, wing-backs who drop to
# full-back out of possession and central mids who drop to DM. Supplied by the
# user from the FM tactics screen.
#   x: 0 = left touchline, 100 = right    y: 0 = own goal, 100 = opposition goal
SHAPE = [
    # id     in-poss  out-poss  eligible positions        role                x_ip y_ip x_op y_op
    ("GK",   "BGK",   "SK",   ["GK"],                     "Sweeper keeper",     50,  6,  50,  6),
    ("DCL",  "OCB",   "CB",   ["DC"],                     "Ball-playing CB",    28, 22,  33, 24),
    ("DCC",  "BCB",   "CB",   ["DC"],                     "Ball-playing CB",    50, 19,  50, 22),
    ("DCR",  "OCB",   "CB",   ["DC"],                     "No-nonsense CB",     72, 22,  67, 24),
    ("WBL",  "AWB",   "FB",   ["WBL", "DL", "ML"],        "Winger",             10, 44,  10, 27),
    ("WBR",  "AWB",   "FB",   ["WBR", "DR", "MR"],        "Winger",             90, 44,  90, 27),
    ("CML",  "CHM",   "DM",   ["MC", "DM"],               "Deep playmaker",     38, 54,  38, 42),
    ("CMR",  "CHM",   "DM",   ["MC", "DM"],               "Box-to-box",         62, 54,  62, 42),
    ("AML",  "IF",    "W",    ["AML", "ML", "AMC"],       "Winger",             13, 79,  13, 73),
    ("AMR",  "IF",    "W",    ["AMR", "MR", "AMC"],       "Winger",             87, 79,  87, 73),
    ("AMC",  "SS",    "AM",   ["AMC", "ST", "MC"],        "Advanced forward",   50, 76,  50, 71),
]
DEFAULT_SHAPE = list(SHAPE)
SLOT_IDS = [s[0] for s in SHAPE]
SHAPE_BY_ID = {s[0]: s for s in SHAPE}

# Martin's tactic, supplied from the FM26 tactics screen on 16 October 2026.
# This is configuration from the screenshot, not automatic memory detection:
# the reader cannot identify the active saved tactic or decode both phases.
#   in possession      BGK | BCB CB BCB | AWB CHM CHM AWB | AP  | CFD CFD
#   out of possession   SK | WCB CB WCB | WB  DM  DM  WB  | SCM | SCF SCF
#
# A tenth element, when present, is the out-of-possession position list. A slot
# uses its IP position for Meta and reports familiarity in both phases; a nine-element
# slot is the same position in both.
ROSE_TACTIC_NAME = "Your tactic: 3-4-1-2 (from screenshot)"
ROSE_SHAPE = [
    # id     in-poss out-poss  in-poss positions        role                 x_ip y_ip x_op y_op  out-poss positions
    ("GK",   "BGK",  "SK",   ["GK"],                  "Sweeper keeper",     50,  6,  50,  6),
    ("DCL",  "BCB",  "WCB",  ["DC"],                  "Ball-playing CB",    30, 22,  30, 22),
    ("DC",   "CB",   "CB",   ["DC"],                  "No-nonsense CB",     50, 22,  50, 22),
    ("DCR",  "BCB",  "WCB",  ["DC"],                  "Ball-playing CB",    70, 22,  70, 22),
    ("WBL",  "AWB",  "WB",   ["WBL", "DL", "ML"],     "Winger",             10, 44,  10, 39),
    ("MCL",  "CHM",  "DM",   ["MC", "DM", "AMC"],     "Box-to-box",         37, 54,  37, 39,  ["DM", "MC"]),
    ("MCR",  "CHM",  "DM",   ["MC", "DM", "AMC"],     "Box-to-box",         63, 54,  63, 39,  ["DM", "MC"]),
    ("WBR",  "AWB",  "WB",   ["WBR", "DR", "MR"],     "Winger",             90, 44,  90, 39),
    ("AMC",  "AP",   "SCM",  ["AMC", "MC"],           "Deep playmaker",     50, 72,  50, 56,  ["MC", "DM"]),
    ("STL",  "CFD",  "SCF",  ["ST", "AMC"],           "Advanced forward",   37, 90,  37, 90),
    ("STR",  "CFD",  "SCF",  ["ST", "AMC"],           "Advanced forward",   63, 90,  63, 90),
]


def use_shape(shape):
    """Point this module at a shape.

    SHAPE is module-level because every function here reads it, and threading it
    through a dozen signatures would be a bigger change than the problem
    deserves. `analyse` sets it once per run, from the tactic in memory where
    one is readable and from DEFAULT_SHAPE where it is not, so nothing else has
    to know where the shape came from.

    This matters more than it looks. Until 10 September 2026 SHAPE was Celtic's
    strikerless 3-4-3, typed in by hand, and it stayed that way when the save
    changed to Arsenal - so the squad was being picked against a shape the club
    does not play.
    """
    global SHAPE, SLOT_IDS, SHAPE_BY_ID
    SHAPE = list(shape)
    SLOT_IDS = [s[0] for s in SHAPE]
    SHAPE_BY_ID = {s[0]: s for s in SHAPE}

DEPTH_TARGET = 2        # two players for every position
KEEPER_DEPTH = 3        # except goalkeepers, where you carry a third

# A name in the second slot is not cover. A backup only counts if he could
# actually play the game: within a quarter of the first choice, and a senior
# footballer rather than an academy number. Without this a 43-ability
# seventeen-year-old made a centre-back position read as "covered".
COVER_RATIO = 0.75
COVER_FLOOR = 55

# Loan policy (Martin's rule, September 2026). A loan is for a young player who
# still has real growth left in him; everyone else outside the top two is a sale.
# "20% of his potential still to reach" is read as (PA - CA) >= 0.20 * PA, so a
# 22-year-old on 118 with 143 potential is 17% unrealised and therefore a sale,
# not a loan.
LOAN_MAX_AGE = 22
LOAN_MIN_UNREALISED = 0.20
LOAN_MIN_CA = 60          # below this no club takes him on loan; he stays in the academy

# Loans IN (Martin, 11 Sept 2026). Whether a club would lend a player is not read
# from the game - the loan-listed flag is not decoded - so it is inferred from
# his place at his own club. See the loans-in block in analyse.
LOAN_IN_MAX_AGE = 23      # older players are not loaned down to get games
LOAN_IN_MIN_AGE = 18      # a 16-year-old Spurs scholar is not loaned to non-league
LOAN_SPARE_RANK = 18      # outside his club's top 18 by ability: not in their plans
_TEAM_CLUB = {}           # (pid, team address) -> club address, for loans

# Recruitment policy: ability per pound, biased towards players who are still
# getting better. MIN_UPGRADE keeps Rose Bot from recommending a transfer to gain
# one ability point.
MIN_UPGRADE = 4
PROSPECT_MAX_AGE = 23
BUY_MAX_AGE = 30

# The third name in every position: the one who is the future there. He is not
# competing for the shirt yet - if he were he would be first or second choice -
# so the test is not how good he is now. It is that he is young enough to still
# get there and that his ceiling is above BOTH the men ahead of him. A prospect
# whose ceiling is below the incumbent's is not a succession plan, he is a
# squad number.
FUTURE_MAX_AGE = 21
FUTURE_MIN_HEADROOM = 12      # points of CA still to come, or he is finished growing

# Resale. An older signing is a wasting asset: you pay the fee, you never get it
# back, and the wage runs for the whole contract. FM's own valuation is flat to
# about 26 and falls away to nothing by 33, so this is the fraction of a fee you
# would expect to recover when you come to sell. RESALE_HORIZON is how long you
# assume you hold him before that happens.
RESALE_HORIZON = 3


def resale_fraction(age_at_sale):
    """What fraction of a fee you get back selling a player of this age."""
    if age_at_sale <= 26:
        return 1.0
    if age_at_sale >= 33:
        return 0.0
    return round(1.0 - (age_at_sale - 26) / 7.0, 3)

# Squad floors. Rose Bot will not strip a club below a squad it can field.
MIN_SQUAD = 20
MIN_KEEPERS = 3


def managers(rose):
    """Every human manager in the save, and the club each one runs."""
    out = []
    for a in rose.human_managers:
        first = rose.name_at(a + fm26.OFF_M_FIRST_NAME)
        last = rose.name_at(a + fm26.OFF_M_LAST_NAME)
        nm = " ".join(x for x in (first, last) if x)
        if not nm:
            continue
        team, club = rose.manager_club(a)
        out.append({"addr": "0x%x" % a, "name": nm,
                    "team": "0x%x" % team if team else None, "club": club})
    return out


# ------------------------------------------------------------------ fit
def attributes_loaded(p):
    """FM only loads full attributes for players inside the leagues you selected.

    Everyone else carries an ability and a potential but blank attributes, so
    every role rating comes out near 1/20. Recommending one of those is
    recommending a player Rose Bot cannot actually judge - Kurt Zouma came back
    as a 2.9/20 centre-back - so they are excluded from every suggestion.
    """
    return sum(p.attributes.values()) >= 250


def real_cover(first_ca, backup_ca):
    """Is the second choice genuinely a backup, or just the next name down?"""
    if not backup_ca:
        return False
    return backup_ca >= max(first_ca * COVER_RATIO, COVER_FLOOR)


def eligible(p, positions, threshold=15):
    return any(p.positions.get(pos, 0) >= threshold for pos in positions)


def slot_covers(slot):
    """Every position a player could fill this slot from, both phases."""
    oop = slot[9] if len(slot) > 9 else []
    return list(slot[3]) + [x for x in oop if x not in slot[3]]


def familiarity(p, positions):
    """Best positional rating the player has for this slot, 1..20 (20 = natural)."""
    return max((p.positions.get(x, 0) for x in positions), default=0)


def _fam_factor(fam):
    """Historical report helper used by archived jobs."""
    return engine.ratings.familiarity_factor(fam)


def slot_phases(slot):
    """Actual FM positions, not the legacy list of possible cover positions."""
    ip = slot[3][0]
    op = slot[9][0] if len(slot) > 9 and slot[9] else ip
    return ip, op


def slot_eligible(p, slot, threshold=None):
    return selection.eligible(p, slot, threshold, _CURRENT_MODEL.get())


def slot_position(slot):
    """The FM position code this slot is scored as.

    The first entry of a slot's eligible list is always the position the slot
    actually is - DCL is a DC, WBL is a WBL, AML is an AML - and the rest are
    the positions a player can cover it from.
    """
    return slot[3][0]


def slot_fit(p, slot):
    """Attribute Meta at the configured IP position."""
    return selection.fit(p, slot, _CURRENT_MODEL.get())


def slot_rating(p, slot):
    """Score first; CA is a true tiebreak, never added to the score."""
    return (slot_fit(p, slot), p.ca or 0, -p.address)


# ---------------------------------------------------------- depth chart
def depth_chart(squad, levels=DEPTH_TARGET, shape=None, controls=None):
    """Optimise the complete XI, then its backups, without reusing a player."""
    shape = shape if shape is not None else SHAPE
    controls = controls or {}
    used, chart = set(), {slot[0]: [] for slot in shape}
    excluded = set(controls.get('excluded', []))
    # Reserve explicitly chosen backups so the XI cannot consume them.
    backups = controls.get('backups', {})
    for level in range(max(levels, KEEPER_DEPTH)):
        slots = [s for s in shape if level < (KEEPER_DEPTH if s[3] == ['GK'] else levels)]
        pool = [p for p in squad if p.address not in used]
        pins = controls.get('pins', {}) if level == 0 else backups if level == 1 else {}
        selected = selection.assign(pool, slots, _CURRENT_MODEL.get(), pins,
                                    excluded | (set(backups.values()) if level == 0 else set()))
        for slot in slots:
            p = selected.get(slot[0])
            if p is not None:
                used.add(p.address)
                chart[slot[0]].append((p, slot_fit(p, slot)))
        if level == 0 and any(sid not in chart or not chart[sid] for sid in backups):
            raise ValueError('A reserved backup leaves a starter slot empty. Clear that backup pin or choose another starter.')
    return chart, used


def prospect_for(slot, pool, chart, used, age_of, project):
    """The young player who is the future in this slot.

    Deliberately not "the third best player here". Third choice is a squad
    number; this is the one worth keeping a shirt warm for. Three tests, all of
    which have to pass:

      - young enough that the ceiling is still reachable
      - a ceiling above BOTH the men ahead of him, not just the second choice
      - real headroom left, so a 20-year-old already at his ceiling is out

    Ranked on projected ability rather than raw potential, because a 16-year-old
    with 190 potential and a 100-point gap almost never closes it, and ranking on
    potential alone would put him ahead of every real prospect in the squad.

    `pool` is the whole CLUB, not the first-team squad. Arsenal's senior squad is
    23 players and 22 of them are first or second choice somewhere, so drawing
    prospects from it found nobody at all - the youngsters are registered to the
    B team and the under-21s, which are separate db::TEAM objects under the same
    club. Same trap as the human-manager filter.
    """
    rank = chart.get(slot[0], [])
    ahead = [p for p, _ in rank[:2]]
    # A retained third keeper can also qualify as this slot's prospect.
    reserved_here = {p.address for p, _ in rank[2:]}
    bar = max([p.pa or 0 for p in ahead], default=0)
    best, score = None, -1.0
    for p in pool:
        if (p.address in used and p.address not in reserved_here) or not p.name or not attributes_loaded(p):
            continue
        if not slot_eligible(p, slot):
            continue
        age = age_of(p)
        if age is None or age > FUTURE_MAX_AGE:
            continue
        if (p.pa or 0) <= bar:
            continue
        if (p.pa or 0) - (p.ca or 0) < FUTURE_MIN_HEADROOM:
            continue
        v = project(p.ca, p.pa, age)
        if v > score:
            best, score = p, v
    return best, score


def best_slot_for(p, shape=None, rankings=None):
    """The slot this player is worth most in, however crowded it already is."""
    best, score = None, (-1.0, -1, 0)
    for slot in (shape if shape is not None else SHAPE):
        if not slot_eligible(p, slot):
            continue
        f = slot_rating(p, slot)
        if rankings is not None:
            displayed = rankings.slot_score(f[0], slot, _CURRENT_MODEL.get())
            if displayed is None:
                continue
            f = (displayed, *f[1:])
        if f > score:
            best, score = slot, f
    if best is None:
        return None, None
    return best, slot_fit(p, best)


def shape_xi(shape, chart, prospects, age_of, rankings):
    """Present the same assignments used by the recruitment analysis."""
    out = []
    for slot_t in shape:
        sid, ip, op, positions, role, xi_, yi_, xo_, yo_ = slot_t[:9]
        rank = chart[sid]
        pl, sc = rank[0] if rank else (None, 0)
        bk, bsc = rank[1] if len(rank) > 1 else (None, 0)
        model = _CURRENT_MODEL.get()
        def display(score):
            return rankings.slot_score(score, slot_t, model)
        explanation = selection.explain(pl, slot_t, model) if pl else None
        explanation = rankings.explanation(explanation, slot_t, model)
        sc, bsc = display(sc) if pl else None, display(bsc) if bk else None
        out.append({
            "slot": sid, "in_poss": ip, "out_poss": op, "role": role,
            "required_foot": selection.required_foot(slot_t),
            "preferred_foot": selection.preferred_foot(slot_t),
            "foot_rule": selection.foot_rule(slot_t, model),
            "minimum_oop_familiarity": selection.minimum_oop_familiarity(slot_t),
            "familiarity_rule": selection.familiarity_rule(slot_t),
            "x_ip": xi_, "y_ip": yi_, "x_op": xo_, "y_op": yo_,
            "uid": pl.uid if pl else None,
            "addr": "0x%x" % pl.address if pl else None,
            "name": pl.name if pl else None,
            "ca": pl.ca if pl else 0, "pa": pl.pa if pl else 0,
            "wage": pl.wage if pl else None,
            "value": (pl.value or 0) if pl else 0,
            "meta": sc if pl else None,
            "fit": sc if pl else None,
            "role_score": round(engine.role_score(pl, role), 1) if pl else 0,
            "explanation": explanation,
            "pressure": pl.attributes.get("Pressure") if pl else None,
            "professionalism": pl.attributes.get("Professionalism") if pl else None,
            "flags": engine.filter_fails(pl) if pl else [],
            "fam": pl.positions.get(slot_phases(slot_t)[0], 0) if pl else 0,
            "positions": "/".join(pl.natural_positions) if pl else "",
            "backup_uid": bk.uid if bk else None,
            "backup_addr": "0x%x" % bk.address if bk else None,
            "backup": bk.name if bk else None,
            "backup_ca": bk.ca if bk else 0,
            "backup_fam": bk.positions.get(slot_phases(slot_t)[0], 0) if bk else 0,
            "backup_meta": bsc if bk else None,
            "backup_fit": bsc if bk else None,
            "backup_score": round(engine.role_score(bk, role), 1) if bk else 0,
            "cover_ok": real_cover(pl.ca if pl else 0, bk.ca if bk else 0),
            "third": rank[2][0].name if len(rank) > 2 else None,
            "third_ca": rank[2][0].ca if len(rank) > 2 else 0,
        })
        pr, proj = prospects.get(sid, (None, 0))
        choices = []
        shadow_striker = selection.shadow_striker(slot_t, _CURRENT_MODEL.get())
        prospect_fit = display(slot_fit(pr, slot_t)) if pr else None
        for player, score in ((pl, sc), (bk, bsc), (pr, prospect_fit)):
            if player is None:
                choices.append(None)
                continue
            choices.append({"addr": hex(player.address), "name": player.name, "key": selection.player_key(player),
                            "attribute_levels": {name: level for name, level in player.attributes.items()
                                                 if 0 < player.raw.get(name, 0) <= 100},
                            "ca": player.ca, "pa": player.pa,
                            "meta": score,
                            "pitch_potential_meta": display(selection.potential_fit(player, slot_t, age_of(player), model)),
                            "familiarity": {pos: player.positions.get(pos, 0)
                                            for pos in slot_phases(slot_t)}})
            if shadow_striker:
                striker_meta = engine.matchlab.score(player.raw, "ST")
                choices[-1]["striker_meta"] = rankings.position_score(striker_meta, "ST")
        out[-1].update({
            "shadow_striker": shadow_striker,
            "meta_role": selection.role_profile(slot_t) if _CURRENT_MODEL.get() == 'matchlab' else None,
            "choices": choices, "meta_position": slot_phases(slot_t)[0], "phase_positions": slot_phases(slot_t),
            "prospect": pr.name if pr else None,
            "prospect_uid": pr.uid if pr else None,
            "prospect_addr": "0x%x" % pr.address if pr else None,
            "prospect_ca": pr.ca if pr else 0,
            "prospect_pa": pr.pa if pr else 0,
            "prospect_age": age_of(pr) if pr else None,
            "prospect_meta": prospect_fit if pr else None,
            "prospect_fit": prospect_fit,
            "prospect_projected": round(proj, 1) if pr else 0,
            # the ceiling he has to beat to count as the future here
            "prospect_bar": max([p.pa or 0 for p, _ in rank[:2]], default=0),
            "prospect_note": None if pr else (
                "nobody at the club under %d clears a ceiling of %d"
                % (FUTURE_MAX_AGE + 1, max([p.pa or 0 for p, _ in rank[:2]], default=0))),
        })
    return out


# ------------------------------------------------------- can we sign him
# Rose Bot recommending Lamine Yamal to Celtic is not a scouting error, it is
# a missing constraint. FM works out whether a player is interested at the
# moment you approach him, so there is no "would join" flag sitting in the save
# to read. Every input to that decision is readable, though, and two of them
# only became readable when the person attributes at +760 were decoded.

# Recruitment preferences for likely availability. Exact cutoffs are club policy.
REP_STRETCH = 900         # how far above the club's own level is still gettable
REP_IMPOSSIBLE = 1800     # beyond this he does not take the call
AMBITION_HIGH = 15
LOYALTY_STUCK = 18

# Work permits. Martin, 11 Sept 2026: "as Hornchurch I don't think we are really
# able to attract foreign players" - Rose Bot was recommending Tommaso Del Lungo,
# an Italian at an Italian club. In the UK and Ireland only British and Irish
# players sign without a permit, and below the professional leagues a club does
# not get one, so for such a club the market is these nationalities and nobody
# else. WORK_PERMIT_MAX_REP is where that stops being true: above it (a
# professional club) permits are obtainable and the gate is not applied. The
# figure is squad reputation on this save - see squad_reputation. Elsewhere in
# the world the rules are not modelled and nobody is excluded on nationality.
FREE_MOVEMENT = {code: {"ENG", "SCO", "WAL", "NIR", "IRL"}
                 for code in ("ENG", "SCO", "WAL", "NIR", "IRL")}
WORK_PERMIT_MAX_REP = 4200    # measured on this save: National League median
                              # 3,919, League Two 4,564, Hornchurch 3,326

_NATION_CODES = {}


def nation_code(rose, nation_addr):
    """FM's three-letter code for a db::NATION ("ENG", "ITA"), cached."""
    if not nation_addr:
        return None
    key = (rose.pid, nation_addr)
    if key not in _NATION_CODES:
        _NATION_CODES[key] = fm26.read_text(rose.read_at, nation_addr + fm26.OFF_N_CODE)
    return _NATION_CODES[key]


def club_nation_code(rose, team_addr):
    """The nation a team's club belongs to: TEAM +48 -> CLUB +216 -> NATION."""
    club = rose.u64(team_addr + fm26.OFF_T_CLUB)
    if not (0x10000000000 < club < 0x7FF000000000):
        return None
    return nation_code(rose, rose.u64(club + fm26.OFF_CL_NATION))


def market_nations(rose, team_addr, our_rep):
    """(our nation code, the nationalities we can sign, or None for no limit)."""
    ours = club_nation_code(rose, team_addr)
    if ours in FREE_MOVEMENT and our_rep <= WORK_PERMIT_MAX_REP:
        return ours, FREE_MOVEMENT[ours]
    return ours, None


def asking_price(p):
    """Verified club-set price, if available, for callers exporting this column."""
    return p.asking_price


def planning_fee(p):
    """Stored transfer value used for recruitment budgeting."""
    return 0 if p.unattached else (p.value or None)


def human_teams(rose, exclude=None):
    """Team addresses run by a human manager, other than the one we are running.

    A club with a person in charge does not behave like the market. It will not
    sell you its best player because the numbers add up, it is not going to
    accept a bid the AI would take, and half the time the human has no intention
    of selling at all. Recommending a signing from one is advice that cannot be
    acted on, which is worse than no advice.

    In the current save that is Rangers and Celtic. Rose Bot is itself a human
    manager as far as FM is concerned, so the club being analysed is excluded
    from the exclusion.
    """
    out = set()
    for m in managers(rose):
        if not m.get("team"):
            continue
        addr = int(m["team"], 16)
        if exclude and addr == exclude:
            continue
        out.add(addr)
    return out


def squad_reputation(squad):
    """The club's pulling power: median reputation of its best eleven.

    Club reputation is not a plain field in db::CLUB or db::TEAM - two levels
    of pointer-walking found only competition reputation - so this stands in
    for it, and arguably reads better anyway: it says who plays here now
    rather than who the club used to be. On this save it gives Real Madrid
    8300, Celtic 6550, Hearts 5900 and the Highland League clubs about 2500.
    """
    reps = [p.reputation_current for p in sorted(squad, key=lambda x: -(x.ca or 0))[:11]
            if 0 < (p.reputation_current or 0) <= 10000]
    return round(statistics.median(reps)) if reps else 0


def signable(p, bid, our_rep, budget, years_left=None, nation=None, allowed=None):
    """Could this club actually sign him? Returns (ok, reason).

    Five gates, the hard ones first. None of them is a judgement about how good
    he is - that is the rating's job - they are about whether the transfer could
    happen at all. `allowed` is the set of nationalities that need no work
    permit here (see market_nations); None means no limit.
    """
    if allowed is not None and nation not in allowed:
        return False, ("%s national - he would need a work permit, and a club at "
                       "this level is excluded by Rosebot's conservative permit assumption; verify in FM" % (nation or "unknown"))
    if bid is None:
        return False, "the stored price is unknown; check the fee in FM"
    if budget:
        if bid and bid > budget["transfer_budget"]:
            return False, ("costs about %s against a %s transfer budget"
                           % (_money(bid), _money(budget["transfer_budget"])))
        wage = p.wage
        if wage is None:
            return False, "the current wage is unknown; check the weekly commitment"
        if wage > budget["wage_headroom"]:
            return False, ("earns %s a week against %s of wage headroom"
                           % (_money(wage), _money(budget["wage_headroom"])))
    rep = p.reputation_current or 0
    if our_rep and rep > our_rep + REP_IMPOSSIBLE:
        return False, ("reputation %s against the club's %s - he would not take "
                       "the call according to Rosebot's interest estimate; actual interest is unknown" % (f"{rep:,}", f"{our_rep:,}"))
    amb = p.attributes.get("Ambition")
    if (our_rep and rep > our_rep + REP_STRETCH and amb and amb >= AMBITION_HIGH):
        return False, ("reputation %s and ambition %d - a step down he would not "
                       "take according to Rosebot's estimate" % (f"{rep:,}", amb))
    loy = p.attributes.get("Loyalty")
    if loy and loy >= LOYALTY_STUCK and (years_left or 0) >= 2:
        return False, ("loyalty %d with %.1f years still to run - he is not "
                       "leaving according to Rosebot's estimate" % (loy, years_left))
    return True, None


# --------------------------------------------------------- recruitment
def role_opening(choices, rival_choices):
    """Choose a recruitment priority from players assigned to this exact role."""
    if not choices:
        return {'need': 'hole', 'severity': 100, 'reference_fit': None, 'reference_name': None}
    first, starter_fit = choices[0]
    if len(choices) < 2:
        return {'need': 'no cover', 'severity': 60, 'reference_fit': None, 'reference_name': None}
    backup, backup_fit = choices[1]
    rivals = [r[0][1] for r in rival_choices if r]
    typical = statistics.median(rivals) if rivals else None
    starter_gap = max(0, typical - starter_fit) if rivals else 0
    cover_peers = [r[1][1] for r in rival_choices if len(r) > 1]
    cover_bar = max(.85 * starter_fit, statistics.median(cover_peers) if cover_peers else 0)
    cover_gap = max(0, cover_bar - backup_fit)
    if cover_gap > starter_gap:
        return {'need': 'thin', 'severity': cover_gap, 'reference_fit': backup_fit, 'reference_name': backup.name}
    return {'need': 'upgrade' if starter_gap else 'ok', 'severity': starter_gap,
            'reference_fit': starter_fit, 'reference_name': first.name}


def clears_role_opening(player, slot, age, reference_fit):
    """Return current and projected upgrade eligibility on the same role scale."""
    current = selection.eligible_fit(player, slot)
    if current is None:
        return False, False
    if reference_fit is None or current > reference_fit:
        return True, False
    projected = selection.potential_fit(player, slot, age) if age <= PROSPECT_MAX_AGE else None
    return False, projected is not None and projected > reference_fit


def value_score(gain, bid, reference_fee):
    """Ability gained per pound, on a scale a human can read.

    A free transfer keeps all of its gain. A player costing the reference fee
    keeps half. One costing four times it keeps a fifth. This is deliberately
    club-relative: "cheap" for Celtic is not "cheap" for Real Madrid, and the
    reference is set from what the club's own best player is worth.
    """
    return gain / (1.0 + max(0, bid or 0) / max(reference_fee, 1))


def recruitment_order(target, slot, model):
    fit = target['meta']
    primary = target['position_meta'] if model == 'matchlab' and selection.role_profile(slot) else fit
    return (primary is None, -(primary or 0), -fit, target['address'])


def candidate(p, row, slot, floor, age, rose, reference_fee):
    """Score one possible signing for one slot of the shape.

    Four things, kept separate so the UI can show why: what he fixes today
    (upgrade), what he grows into (growth), what the world is charging for him
    (surplus, and the fee), and what the fee will be worth when you are finished
    with him (resale). That last one was missing, which is why 29-year-olds were
    coming out level with 24-year-olds at the same price.
    """
    bid = planning_fee(p)
    projected = row["projected"]
    upgrade = p.ca - floor                       # better than what you have, now
    growth = max(0.0, projected - p.ca)          # and better again in three years
    # what the XI is worth once he has developed
    gain = max(0.0, projected - floor)
    vs = value_score(gain, bid, reference_fee)
    fit = slot_fit(p, slot)

    # Resale. Signing a 29-year-old is not the same transaction as signing a
    # 24-year-old at the same price: by the time you are done with him the fee
    # is gone and the wage has run for three years. Only the part of the fee you
    # will never see again is a real cost, so charge that rather than the whole
    # bid, and charge it against what a signing at this club normally costs.
    keeps = resale_fraction(age + RESALE_HORIZON)
    sunk = (bid or 0) * (1.0 - keeps)
    return {
        "uid": p.uid, "address": p.address, "addr": "0x%x" % p.address,
        "name": p.name, "club": p.club, "ca": p.ca, "pa": p.pa,
        "age": age, "wage": p.wage, "value": p.value or 0, "bid": bid,
        "nation": nation_code(rose, p.nation_addr),
        "expiry": str(p.contract_expiry) if p.contract_expiry else None,
        "years_left": row["years_left"],
        "projected": projected, "headroom": p.pa - p.ca,
        "unrealised": round((p.pa - p.ca) / p.pa * 100, 1) if p.pa else 0,
        "improvement": upgrade, "growth": round(growth, 1),
        "gain": round(gain, 1),
        "per_million": round(gain / max(bid or 0, 1) * 1_000_000, 2) if bid else None,
        "value_score": round(vs, 2),
        "resale": round(keeps * 100),
        "sunk": int(sunk),
        "age_at_sale": age + RESALE_HORIZON,
        "surplus": row["surplus"],
        "role_score": round(engine.role_score(p, slot[4]), 1),
        "meta": fit,
        "position_meta": engine.meta_score(p, slot[3][0]),
        "pressure": p.attributes.get("Pressure"),
        "professionalism": p.attributes.get("Professionalism"),
        "ambition": p.attributes.get("Ambition"),
        "loyalty": p.attributes.get("Loyalty"),
        "flags": engine.filter_fails(p),
        "fit": fit,
        "phases": selection.assignments(p, slot, _CURRENT_MODEL.get()),
        "score": fit,
        "prospect": age <= PROSPECT_MAX_AGE and growth >= 6,
    }


# ------------------------------------------------------------- analysis
def analyse(rose, team_addr, game_year=2032, max_targets=3, tactic_index=None,
            own_club=False, controls=None, model='matchlab'):
    if model not in selection.MODELS:
        raise ValueError('Unknown rating model.')
    controls = controls or {}
    if not isinstance(controls, dict) or any(k not in ('pins', 'backups', 'excluded') for k in controls):
        raise ValueError('Invalid squad controls.')
    for key in ('pins', 'backups'):
        if not isinstance(controls.get(key, {}), dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in controls.get(key, {}).items()):
            raise ValueError('Pins must map slot names to player keys.')
    if not isinstance(controls.get('excluded', []), list) or any(not isinstance(k, str) for k in controls.get('excluded', [])):
        raise ValueError('Unavailable players must be a list of player keys.')
    if set(controls.get('pins', {}).values()) & set(controls.get('backups', {}).values()):
        raise ValueError('A player cannot be pinned as both starter and backup.')
    token = _CURRENT_MODEL.set(model)
    try:
        return _analyse(rose, team_addr, game_year, max_targets, tactic_index, own_club, controls)
    finally:
        _CURRENT_MODEL.reset(token)


def club_roster(rose, team_addr, squad):
    """Include other club teams, confirming identity rather than a short name alone."""
    club_addr = rose.u64(team_addr + engine.fm26.OFF_T_CLUB)
    if getattr(rose, 'rosters', None) is not None:
        if team_addr not in rose.rosters.club_teams.get(club_addr, ()):
            raise ValueError('Could not verify this club’s team list. Update the game read.')
        members = rose.rosters.club_members(club_addr)
        return [p for p in rose.players if p.address in members]
    teams = {team_addr: True}
    rows = []
    for p in rose.players:
        if p.team_addr != team_addr:
            if not club_addr or not p.team_addr or p.club != squad[0].club:
                continue
            if p.team_addr not in teams:
                teams[p.team_addr] = rose.u64(p.team_addr + engine.fm26.OFF_T_CLUB) == club_addr
            if not teams[p.team_addr]:
                continue
        rows.append(p)
    return rows


def _analyse(rose, team_addr, game_year, max_targets, tactic_index, own_club, controls):
    players = rose.players
    today = rose.today(game_year)
    ranks = world.for_rose(rose)
    model = _CURRENT_MODEL.get()

    def age_of(p):
        return development.age_on(p.dob, today)

    membership = getattr(rose, 'rosters', None)
    senior = membership.team_players.get(team_addr, ()) if membership is not None else None
    squad = ([p for p in players if p.address in senior] if senior is not None else
             [p for p in players if p.team_addr == team_addr])
    if not squad:
        return {"error": "no players found for that team"}
    senior_player = next((p for p in squad if p.team_addr == team_addr), squad[0])
    comp, club = senior_player.comp_addr, senior_player.club
    club_pool = club_roster(rose, team_addr, squad)
    club_addresses = {p.address for p in club_pool}
    loan_directions = (membership.loan_directions(rose.u64(team_addr + engine.fm26.OFF_T_CLUB), club_pool)
                       if membership is not None else {})
    available_club = [p for p in club_pool if loan_directions.get(p.address) != 'out']
    if membership is not None:
        squad = available_club
    # An old starter or backup pin may outlive a loan. Keep the saved choice
    # in the workspace while using only currently available pins for this XI.
    away_keys = {selection.player_key(p) for p in club_pool if loan_directions.get(p.address) == 'out'}
    if away_keys:
        controls = {**controls, **{kind:{slot:key for slot,key in controls.get(kind, {}).items() if key not in away_keys}
                                   for kind in ('pins','backups')}}

    # ---- configured phases for our club, saved formation candidates for others
    def fit_of(shape, *, benchmark=False):
        picked = selection.assign(squad, shape, model)
        total = 0
        for slot in shape:
            if slot[0] in picked:
                score = slot_fit(picked[slot[0]], slot)
                total += ranks.slot_score(score, slot, model) if benchmark else score
        return total / max(1, len(shape))

    tactics, chosen = [], None
    try:
        tactics = tactic.rank_tactics(rose, team_addr, squad, fit_of, include_shape=True)
    except Exception as exc:            # reading is best effort, never fatal
        tactics = [{"error": str(exc)}]
    # The screenshot-supplied tactic is our club's default. Other clubs use
    # their best-fitting saved candidate; that does not identify the live tactic.
    rose_entry = {"index": "rose", "addr": None, "name": ROSE_TACTIC_NAME,
                  "count": 11, "keepers": 1, "usable": True, "rose": True,
                  "slots": [s[0] for s in ROSE_SHAPE],
                  "fit": fit_of(ROSE_SHAPE)}
    tactics = [rose_entry] + tactics
    configured, config_errors = tactic_config.load_for(rose, team_addr)
    for entry in configured:
        entry["fit"] = fit_of(entry["shape"])
    tactics = configured + tactics
    usable = [t for t in tactics if t.get("usable")]
    if tactic_index is not None:
        chosen = next((t for t in usable if t["index"] == tactic_index), None)
    if chosen is None:
        if own_club:
            chosen = next(iter(configured), rose_entry)
        else:                           # best fit, since FM does not say which is live
            chosen = next((t for t in usable if not t.get("rose")), None) or rose_entry
    derived = chosen.get("shape")
    analysis_shape = list(ROSE_SHAPE if chosen is rose_entry else (derived or DEFAULT_SHAPE))
    shape_by_id = {s[0]: s for s in analysis_shape}
    slot_ids = list(shape_by_id)
    for t in tactics:
        entry_shape = ROSE_SHAPE if t is rose_entry else t.get('shape')
        if entry_shape and t.get('fit') is not None:
            t['fit'] = fit_of(entry_shape, benchmark=True)
        t["active"] = bool(t.get("index") == chosen["index"]
                           and (chosen is rose_entry or derived))

    rivals = collections.defaultdict(list)
    for p in players:
        if p.comp_addr == comp and p.team_addr and (p.address not in club_addresses or loan_directions.get(p.address) == 'out'):
            rivals[p.team_addr].append(p)

    chart, used = depth_chart(squad, shape=analysis_shape, controls=controls)
    rival_charts = {t: depth_chart(sq, shape=analysis_shape)[0] for t, sq in rivals.items()}

    # The third name in each position, claimed before the clear-out runs so it
    # cannot sell him. Rose Bot was recommending exactly that: a 19-year-old with
    # a higher ceiling than either man ahead of him is outside the top two, and
    # outside the top two used to mean sell.
    # Everyone at the club, not just the senior team: the prospects are in the
    # B team and the under-21s, which are their own db::TEAM objects.
    futures = {}
    prospects = {}
    excluded = set(controls.get("excluded", []))
    prospect_pool = [p for p in available_club if selection.player_key(p) not in excluded]
    # When every outfield role is eligible, pitch order alone can claim a
    # winger as a future centre-back. Compare his roles before allocating him.
    prospect_roles = collections.defaultdict(list)
    if model == 'matchlab' and all(selection.uses_fm_weights(slot) for slot in analysis_shape):
        for p in prospect_pool:
            age = age_of(p)
            if age is None or age > FUTURE_MAX_AGE:
                continue
            best, _ = best_slot_for(p, analysis_shape, ranks)
            if best is not None:
                prospect_roles[selection.role_profile(best)].append(p)
        pools = {slot[0]: prospect_roles[selection.role_profile(slot)] for slot in analysis_shape}
    else:
        pools = {slot[0]: prospect_pool for slot in analysis_shape}
    for slot in analysis_shape:
        pr, proj = prospect_for(slot, pools[slot[0]], chart, used, age_of, rose.project)
        if pr:
            used.add(pr.address)
            futures[pr.address] = (slot, proj)
            prospects[slot[0]] = (pr, proj)

    # ------------------------------------------------ slot by slot
    firsts = [chart[sid][0][0].ca for sid in slot_ids
              if chart[sid] and chart[sid][0][0].ca > 0]
    xi_avg = round(sum(firsts) / len(firsts), 1) if firsts else 0

    slots = []
    for sid, ip, op, positions, role, *_ in analysis_shape:
        rank = chart[sid]
        first = rank[0][0] if rank else None
        second = rank[1][0] if len(rank) > 1 else None
        rival_first = sorted(rc[sid][0][0].ca for rc in rival_charts.values()
                             if rc.get(sid) and rc[sid][0][0].ca > 0)
        rival_second = sorted(rc[sid][1][0].ca for rc in rival_charts.values()
                              if rc.get(sid) and len(rc[sid]) > 1 and rc[sid][1][0].ca > 0)
        median = statistics.median(rival_first) if rival_first else 0
        median2 = statistics.median(rival_second) if rival_second else 0
        my_ca = first.ca if first else 0
        my2 = second.ca if second else 0
        covered = real_cover(my_ca, my2)
        if not first:
            need, severity = "hole", 100
        elif not covered:
            need, severity = "no cover", 60 + max(0, median - my_ca)
        elif my_ca < median:
            need, severity = "upgrade", median - my_ca
        elif my2 < median2 - 8 or my2 < my_ca - 20:
            # thin either against the division or against your own first choice
            need, severity = "thin", max(median2 - my2, (my_ca - my2) * 0.5) * 0.7
        elif my_ca < xi_avg - 5:
            # nobody in the division is better, but this is still the weak link
            # in your own XI, which is what a leading club shops against
            need, severity = "improve", (xi_avg - my_ca) * 0.8
        else:
            need, severity = "ok", 0
        slots.append({
            "slot": sid, "in_poss": ip, "out_poss": op, "role": role,
            "positions": slot_covers(shape_by_id[sid]),
            "player": first.name if first else None,
            "uid": first.uid if first else None,
            "addr": "0x%x" % first.address if first else None,
            "ca": my_ca, "pa": first.pa if first else 0,
            "age": age_of(first) if first else None,
            "wage": first.wage if first else None,
            "meta": ranks.slot_score(rank[0][1], shape_by_id[sid], model) if rank else None,
            "fit": ranks.slot_score(rank[0][1], shape_by_id[sid], model) if rank else None,
            "role_score": round(engine.role_score(first, role), 1) if first else 0,
            "pressure": first.attributes.get("Pressure") if first else None,
            "flags": engine.filter_fails(first) if first else [],
            "backup": second.name if second else None,
            "backup_uid": second.uid if second else None,
            "backup_ca": my2,
            "backup_age": age_of(second) if second else None,
            "cover_ok": covered,
            "league_median": round(median, 1),
            "league_median_backup": round(median2, 1),
            "league_best": max(rival_first) if rival_first else 0,
            "gap": round(my_ca - median, 1),
            "need": need, "severity": round(severity, 1),
        })
        if model == 'matchlab' and selection.role_profile(shape_by_id[sid]):
            slots[-1]['role_opening'] = role_opening(rank, [rc.get(sid, []) for rc in rival_charts.values()])

    # ------------------------------- who is surplus, and what to do with him
    n_keepers = sum(1 for p in squad if p.positions.get("GK", 0) == 20)
    loans, sells, cover = [], [], []
    for p in available_club:
        if loan_directions.get(p.address) == 'in' and p.address not in futures:
            continue  # Available for the XI and backups; the parent club owns any sale or onward loan.
        if selection.player_key(p) in excluded:
            cover.append({"uid": p.uid, "addr": hex(p.address), "name": p.name, "slot": "Unavailable", "verdict": "hold", "why": "Marked unavailable by you; no sale is inferred."})
            continue
        if p.address in futures:
            slot, proj = futures[p.address]
            cover.append({
                "uid": p.uid, "addr": "0x%x" % p.address, "name": p.name,
                "ca": p.ca, "pa": p.pa, "age": age_of(p), "wage": p.wage,
                "value": p.value or 0, "slot": slot[0], "role": slot[4],
                "fit": ranks.slot_score(slot_fit(p, slot), slot, model),
                "projected": round(proj, 1), "headroom": max(0, p.pa - p.ca),
                "unrealised": round((p.pa - p.ca) / p.pa * 100, 1) if p.pa else 0,
                "positions": "/".join(p.natural_positions) or "-",
                "expiry": str(p.contract_expiry) if p.contract_expiry else None,
                "blocked_by": None, "bar": 0, "short_by": 0,
                "ceiling_clears_bar": True,
                "verdict": "future",
                "why": ("%d years old with a ceiling of %d, higher than either man "
                        "ahead of him at %s. He is not competing for the shirt yet and "
                        "he is not meant to be — he is who plays there in three years."
                        % (age_of(p) or 0, p.pa, slot[0])),
            })
            continue
        if p.team_addr != team_addr:
            continue            # a B-team player is not part of the first-team clear-out
        if p.address in used or not p.name or p.ca <= 0:
            continue
        slot, fit = best_slot_for(p, analysis_shape, ranks)
        if slot is None:
            cover.append({"uid": p.uid, "addr": "0x%x" % p.address,
                          "name": p.name, "ca": p.ca, "pa": p.pa,
                          "age": age_of(p), "slot": "Unassigned", "fit": None,
                          "verdict": "review", "why": "No established attacking position or complete rating data for this tactic."})
            continue
        sid = slot[0]
        rank = chart[sid]
        # What it takes to be in the top two here. Normally that is whoever is
        # second choice, but where the "cover" is an academy number the real
        # standard is the squad's own level - otherwise a 43-ability teenager
        # sets the bar and everyone above him looks like a first-team player.
        held = rank[-1][0].ca if rank else 0
        floor = max(0, round(xi_avg - 20))
        bar = max(held, floor)
        bar_name = rank[-1][0].name if (rank and held >= floor) else None
        age = age_of(p)
        if age is None:
            age = 99
        proj = rose.project(p.ca, p.pa, age)
        headroom = max(0, p.pa - p.ca)
        row = {
            "uid": p.uid, "addr": "0x%x" % p.address,
            "name": p.name, "ca": p.ca, "pa": p.pa, "age": age,
            "wage": p.wage, "value": p.value or 0,
            "slot": sid, "role": slot[4], "fit": ranks.slot_score(fit, slot, model),
            "blocked_by": bar_name, "bar": bar,
            "projected": round(proj, 1), "headroom": headroom,
            "short_by": round(bar - p.ca, 1),
            "expiry": str(p.contract_expiry) if p.contract_expiry else None,
            "positions": "/".join(p.natural_positions) or "-",
        }
        is_keeper = p.positions.get("GK", 0) == 20

        unrealised = (p.pa - p.ca) / p.pa if p.pa else 0.0
        row["unrealised"] = round(unrealised * 100, 1)
        row["ceiling_clears_bar"] = p.pa >= bar

        # The questions, in order: is he already good enough for the top two, is
        # he too young to judge, has he got real growth left, and if not he is a
        # sale. The loan test is age and unrealised potential only - that is the
        # rule, deliberately not softened by whether his ceiling clears the bar.
        if p.ca >= bar - 3:
            row["verdict"] = "cover"
            row["why"] = ("only %.0f behind %s — genuinely competitive cover, keep him"
                          % (max(0, bar - p.ca), bar_name or "the man ahead"))
            cover.append(row)
        elif age <= 20 and p.ca < LOAN_MIN_CA:
            # too raw for anyone to take on loan and too young to sell
            row["verdict"] = "academy"
            row["why"] = ("%d ability, %d potential, %d years old — a youth player, not "
                          "a first-team question yet." % (p.ca, p.pa, age))
            cover.append(row)
        elif age <= LOAN_MAX_AGE and unrealised >= LOAN_MIN_UNREALISED:
            row["verdict"] = "loan"
            row["why"] = ("%d now against %d potential at %d years old — %.0f%% of him is "
                          "still to come. He develops playing every week somewhere else, "
                          "not on the %s bench."
                          % (p.ca, p.pa, age, unrealised * 100, club))
            loans.append(row)
        elif is_keeper and n_keepers <= MIN_KEEPERS:
            row["verdict"] = "cover"
            row["why"] = "third keeper — you cannot go below three, keep him"
            cover.append(row)
        else:
            row["verdict"] = "sell"
            if age > LOAN_MAX_AGE:
                reason = ("%d years old, so a development loan is not the answer" % age)
            else:
                reason = ("only %.0f%% of his potential left to reach, under the 20%% that "
                          "makes a loan worth it" % (unrealised * 100))
            row["why"] = ("%s ahead of him and no route past: %s."
                          % (bar_name or "Two players", reason))
            sells.append(row)

    # Squad floor: never recommend cutting below a fieldable squad.
    room = max(0, len(squad) - MIN_SQUAD)
    sells.sort(key=lambda x: -((x["wage"] or 0) * 52 + x["short_by"] * 1000))
    if len(sells) + len(loans) > room:
        keep_n = max(0, room - len(loans))
        for x in sells[keep_n:]:
            x["verdict"] = "cover"
            x["why"] = "squad would drop below %d players — hold on to him for now" % MIN_SQUAD
        cover.extend(sells[keep_n:])
        sells = sells[:keep_n]
    loans.sort(key=lambda x: -x["projected"])

    # ------------------------------------------------------------- buys
    # keyed on the record address, never the uid - see engine.scored()
    scored = {r["address"]: r for r in rose.scored(game_year)}
    top_wage = max((p.wage or 0) for p in squad) or 50000
    top_value = max((p.value or 0) for p in squad) or 5_000_000
    # money the sales would raise, which is what pays for the signings
    sale_income = sum(x["value"] for x in sells)

    # What the club can actually spend, read from db::CLUB_FINANCE rather than
    # invented from the squad. The old yardsticks - a quarter of the most
    # valuable player's worth, the top earner's wage times 1.25 - had no
    # relationship to the club's money and produced targets it could never
    # sign. Celtic on this save has 5,000,000 and 25,000 a week, which is a
    # completely different shopping list from 1.5x the value of its best player.
    budget = rose.finance(team_addr)
    our_rep = squad_reputation(squad)
    our_nation, allowed = market_nations(rose, team_addr, our_rep)
    rival_humans = human_teams(rose, exclude=team_addr)
    # Match on the club, not the team. A club owns several db::TEAM objects -
    # first team, B team, under-21s - and a manager's contract names only the
    # senior one, so filtering on his team address leaves most of his players
    # in the market. Lorenzo Petroni came through as a Rangers target that way.
    human_clubs = sorted({p.club for p in players
                          if p.team_addr in rival_humans and p.club})
    human_club_set = set(human_clubs)
    if budget:
        wage_cap = budget["wage_headroom"]
        fee_cap = budget["transfer_budget"] + sale_income
    else:
        wage_cap = top_wage * 1.25
        fee_cap = top_value * 1.5

    recruitment_slots = [{**s, **s.get('role_opening', {})} for s in slots]
    needs = sorted((s for s in recruitment_slots if s["need"] != "ok"),
                   key=lambda s: -s["severity"])[:4]
    # "Cheap" is relative to what this club can raise: a quarter of the money
    # actually available, so a 5,000,000 budget prices a signing against
    # 1,250,000 rather than against the squad's most expensive asset.
    reference_fee = max(fee_cap * 0.25, 250_000)
    buys = []
    claimed = set()
    for s in needs:
        slot = shape_by_id[s["slot"]]
        depth_buy = s["need"] in ("no cover", "thin")
        floor = (max(s["backup_ca"], round(xi_avg - 20)) if depth_buy else s["ca"])
        min_gain = 3 if depth_buy else MIN_UPGRADE
        cands = []
        for p in players:
            if p.address in club_addresses or not p.name or p.ca <= 0:
                continue
            if p.club in human_club_set:
                continue                   # another manager's club is not a market
            if not slot_eligible(p, slot) or ('role_opening' not in s and not attributes_loaded(p)):
                continue
            age = age_of(p)
            if age is None or age > BUY_MAX_AGE:
                continue
            row = scored.get(p.address)
            if not row:
                continue
            ok, _why = signable(p, planning_fee(p), our_rep, budget, row["years_left"],
                                nation_code(rose, p.nation_addr), allowed)
            if not ok:
                continue
            # He qualifies if he is better NOW, or if he is young enough that
            # what he grows into clears the bar comfortably. The second branch
            # is the one that finds the cheap prospects.
            #
            # The bar rises with age. A 24-year-old who is four better than what
            # you have is a signing you still own in five years; a 30-year-old
            # four better is a year or two of help and a fee you never see
            # again, so he has to be a lot more than four better to be worth it.
            if 'role_opening' in s:
                ready, prospect = clears_role_opening(p, slot, age, s['reference_fit'])
            else:
                needed = min_gain + max(0, age - 27) * 2
                ready = p.ca - floor >= needed
                prospect = age <= PROSPECT_MAX_AGE and row["projected"] - floor >= min_gain + 4
            if not (ready or prospect):
                continue
            c = candidate(p, row, shape_by_id[s["slot"]], floor, age, rose,
                          reference_fee)
            c["ready"] = ready
            cands.append(c)
        cands.sort(key=lambda target: recruitment_order(target, slot, model))
        cands = [c for c in cands if c["address"] not in claimed]
        for c in cands[:max_targets]:
            claimed.add(c["address"])
        s = dict(s)
        s["depth_buy"] = depth_buy
        s["floor"] = floor
        s["targets"] = cands[:max_targets]
        buys.append(s)

    # ---- loans in. At a club with a 1,000 transfer budget this is most of the
    # market: the big clubs' spare young players. Who can be borrowed is
    # inferred, not read:
    #   - 18 to 23, and outside his club's top LOAN_SPARE_RANK by ability
    #     across all its teams, so he is not in their plans
    #   - from a club at least as big as this one (squad reputation), because
    #     loans go down the pyramid, not up it
    #   - the same nationality rule as a transfer: a loan needs a permit too
    # The cost is wages. There is normally no fee; the parent club names a share
    # of his wage when you ask, and that share is not in the save, so Rose Bot
    # assumes the worst case - all of it - and lists only players whose whole
    # wage fits the wage headroom.
    def club_of(t):
        k = (rose.pid, t)
        if k not in _TEAM_CLUB:
            _TEAM_CLUB[k] = rose.u64(t + fm26.OFF_T_CLUB)
        return _TEAM_CLUB[k]

    by_club = collections.defaultdict(list)
    for p in players:
        if p.team_addr:
            by_club[club_of(p.team_addr)].append(p)
    club_rank, club_rep = {}, {}
    for c, ps in by_club.items():
        ps.sort(key=lambda x: -(x.ca or 0))
        for i, x in enumerate(ps):
            club_rank[x.address] = i + 1
        club_rep[c] = squad_reputation(ps)
    wage_room = budget["wage_headroom"] if budget else wage_cap
    our_club = club_of(team_addr)
    loans_in, lclaimed = [], set()
    for s in buys:
        slot = shape_by_id[s["slot"]]
        need_gain = 3 if s["depth_buy"] else MIN_UPGRADE
        lc = []
        for p in players:
            if not p.team_addr or not p.name or p.ca <= 0:
                continue
            c = club_of(p.team_addr)
            if p.address in club_addresses or c == our_club or p.club in human_club_set:
                continue
            if club_rank.get(p.address, 0) <= LOAN_SPARE_RANK:
                continue
            if 'role_opening' not in s and p.ca - s["floor"] < need_gain:
                continue
            age = age_of(p)
            if age is None or not (LOAN_IN_MIN_AGE <= age <= LOAN_IN_MAX_AGE):
                continue
            if club_rep.get(c, 0) < our_rep:
                continue
            if not slot_eligible(p, slot) or ('role_opening' not in s and not attributes_loaded(p)):
                continue
            if s.get('reference_fit') is not None and slot_fit(p, slot) <= s['reference_fit']:
                continue
            if allowed is not None and nation_code(rose, p.nation_addr) not in allowed:
                continue
            if p.wage is None or p.wage > wage_room:
                continue
            if our_rep and (p.reputation_current or 0) > our_rep + REP_IMPOSSIBLE:
                continue
            lc.append({
                "uid": p.uid, "address": p.address, "addr": "0x%x" % p.address,
                "name": p.name, "club": p.club, "nation": nation_code(rose, p.nation_addr),
                "age": age, "ca": p.ca, "pa": p.pa, "wage": p.wage,
                "slot": s["slot"], "club_rank": club_rank[p.address],
                "club_rep": club_rep.get(c, 0),
                "meta": slot_fit(p, slot),
                "position_meta": engine.meta_score(p, slot[3][0]),
                "phases": selection.assignments(p, slot, _CURRENT_MODEL.get()),
                "improvement": p.ca - s["floor"],
                "score": slot_fit(p, slot),
                "fit": slot_fit(p, slot),
            })
        lc.sort(key=lambda target: recruitment_order(target, slot, model))
        lc = [x for x in lc if x["address"] not in lclaimed][:max_targets]
        for x in lc:
            lclaimed.add(x["address"])
        s["loan_targets"] = lc
        loans_in.extend(lc)

    # ---- the open market: the best value in the game for this shape, whether
    # or not the position is currently a weakness. This is the "low value, high
    # potential" list rather than the "fix my worst slot" list.
    bargains = []
    floor = xi_avg - 10
    for p in players:
        if p.address in club_addresses or not p.name or p.ca <= 0:
            continue
        if p.club in human_club_set:
            continue                       # another manager's club is not a market
        if not attributes_loaded(p):
            continue
        age = age_of(p)
        if age is None or age > PROSPECT_MAX_AGE:
            continue
        if (p.pa - p.ca) < 10:
            continue                       # no growth left, not a prospect
        row = scored.get(p.address)
        if not row or row["projected"] < floor:
            continue
        ok, _why = signable(p, planning_fee(p), our_rep, budget, row["years_left"],
                            nation_code(rose, p.nation_addr), allowed)
        if not ok:
            continue
        # the slot he is worth most in, not the first one he happens to qualify for
        slot = None
        best = (-1.0, -1, 0)
        for sl in analysis_shape:
            if not slot_eligible(p, sl):
                continue
            v = slot_rating(p, sl)
            if v > best:
                slot, best = sl, v
        if slot is None:
            continue
        c = candidate(p, row, slot, floor, age, rose, reference_fee)
        c["slot"] = slot[0]
        c["role"] = slot[4]
        bargains.append(c)
    bargains.sort(key=lambda c: -c["value_score"])
    bargains = bargains[:8]

    table = sorted(
        [{"club": sq[0].club, "team": t,
          "xi_avg": round(sum(r[0][0].ca for r in rc.values() if r) /
                          max(1, sum(1 for r in rc.values() if r)), 1)}
         for t, sq in rivals.items() for rc in [rival_charts[t]] if rc]
        + [{"club": club, "team": team_addr, "xi_avg": xi_avg, "you": True}],
        key=lambda r: -r["xi_avg"])

    # Within one slot each benchmark preserves order. Scale retained targets for display.
    def benchmark_target(target, slot):
        target['fit'] = target['score'] = target['meta'] = ranks.slot_score(target['fit'], slot, model)
        target['position_meta'] = ranks.position_score(target['position_meta'], slot[3][0])
        target['phases'] = ranks.anchored_phases(target['phases'])

    for group in buys:
        for target in group['targets']:
            benchmark_target(target, shape_by_id[group['slot']])
    for target in loans_in + bargains:
        benchmark_target(target, shape_by_id[target['slot']])
    for group in buys:
        if 'role_opening' in group:
            reference = ranks.slot_score(group['reference_fit'], shape_by_id[group['slot']], model)
            for target in group['targets'] + group['loan_targets']:
                target['role_gain'] = target['meta'] - reference if reference is not None else None
                target['role_reference'] = group['reference_name']

    shape = shape_xi(analysis_shape, chart, prospects, age_of, ranks)
    try:
        formation = (None if chosen is rose_entry or chosen.get("configured") else
                     tactic.verify(rose, team_addr, analysis_shape, chosen["addr"]))
    except Exception as exc:                       # reading is best effort
        formation = {"read": False, "note": "could not read the tactic: %s" % exc}
    if formation and formation.get("slots"):
        by_slot = {p["slot"]: p for p in formation["slots"]}
        for s in shape:
            m = by_slot.get(s["slot"])
            if m:
                s["from_memory"] = True
                s["col_mask"] = "0x%04x" % m["col"]
                s["line_mask"] = "0x%04x" % m["line"]
                s["raw_b"], s["raw_d"] = m["b"], m["d"]
    filled = sum(1 for s in slots if s["ca"] > 0)
    covered = sum(1 for s in slots if s["cover_ok"])
    selected_at = {selection.player_key(p): sid for sid, rows in chart.items() for p, _ in rows[:1]}
    candidates = {}
    for slot in analysis_shape:
        rows = []
        for p in squad:
            key = selection.player_key(p)
            age = age_of(p)
            explanation = ranks.explanation(selection.explain(p, slot, model), slot, model)
            if key in excluded:
                explanation['eligible'] = False
                explanation['reasons'].append('Marked unavailable by you.')
            assigned = selected_at.get(key)
            rows.append({'key': key, 'uid': p.uid, 'addr': hex(p.address), 'name': p.name,
                         'ca': p.ca, 'pa': p.pa, 'meta': explanation['fit'],
                         'pitch_potential_meta': ranks.slot_score(selection.potential_fit(p, slot, age, model), slot, model),
                         'assigned': assigned, 'selected': assigned == slot[0], **explanation})
        def candidate_order(r):
            oop = r['phases'][1]
            striker_reference = ((oop['familiarity'], oop['striker_meta'] or -1)
                                 if 'striker_meta' in oop and not selection.ignores_familiarity(slot) else (0, 0))
            return (not r['eligible'], -(r['fit'] or -1), -striker_reference[0], -striker_reference[1], -r['ca'], r['key'])
        rows.sort(key=candidate_order)
        candidates[slot[0]] = rows
    squad_rows = [{'key': selection.player_key(p), 'uid': p.uid, 'addr': hex(p.address), 'name': p.name,
                   'dob': str(p.dob), 'ca': p.ca, 'pa': p.pa, 'value': p.value or None,
                   'wage': p.wage, 'expiry': str(p.contract_expiry) if p.contract_expiry else None,
                   'meta': ranks.best(p.raw, p.positions)[1], 'positions': p.positions,
                   'attributes': p.raw} for p in squad]
    assigned_meta = {choice['addr']: (slot['slot'], choice['meta'], choice['pitch_potential_meta'])
                     for slot in shape for choice in slot['choices'] if choice}
    club_rows = []
    for p in club_pool:
        addr = hex(p.address)
        age = age_of(p)
        if addr in assigned_meta:
            position, meta, pitch_potential = assigned_meta[addr]
        else:
            slot, score = best_slot_for(p, analysis_shape, ranks)
            position, meta = (slot[0], ranks.slot_score(score, slot, model)) if slot else (None, None)
            pitch_potential = ranks.slot_score(selection.potential_fit(p, slot, age, model), slot, model) if slot else None
        potential_position, _ = ranks.best(p.raw, p.positions)
        club_rows.append({
            'key': selection.player_key(p), 'addr': addr, 'name': p.name,
            'age': age, 'ca': p.ca, 'pa': p.pa, 'positions': p.positions,
            'meta': meta, 'meta_position': position, 'wage': p.wage,
            'pitch_potential_meta': pitch_potential,
            'potential_meta': ranks.position_score(engine.matchlab.potential_score(p.raw, potential_position, p.ca, p.pa, age), potential_position),
            'potential_meta_position': potential_position,
            'loan_direction': loan_directions.get(p.address),
            'on_loan': loan_directions.get(p.address) == 'in',
            'expiry': str(p.contract_expiry) if p.contract_expiry else None,
            'selected_team': loan_directions.get(p.address) != 'out' and
                             (p.address in senior if senior is not None else p.team_addr == team_addr),
        })
    selection_note = ('Fill the XI and maximise total in-possession selection scores, then select backups by the same rules. '
                      'Displayed IP Meta compares each player with the best eligible player in the loaded world for that slot (99).')
    if any(selection.uses_fm_weights(slot) for slot in analysis_shape):
        selection_note += ' Role Meta uses the published FM27 Database attribute groups. Each role weights the key group average at 16 and the preferred group average at 4. The goalkeeper also has an inverted group weighted at 3.'
    elif any(s['meta_role'] for s in shape):
        selection_note += ' Role Meta uses the club’s key and preferred attributes plus the research weights shown for each role. Transfer and loan recommendations rank qualifying players by Position Meta, then Role Meta.'
    if any(selection.shadow_striker(slot, _CURRENT_MODEL.get()) and not selection.ignores_familiarity(slot)
           for slot in analysis_shape):
        selection_note += ' For a Shadow Striker moving to ST, equal totals favour ST familiarity first, then striker Meta.'
    return {
        'analysis_shape': analysis_shape, 'minimum_familiarity': selection.MINIMUM, 'model': _CURRENT_MODEL.get(),
        'model_version': (selection.MODEL_VERSION + ':' + selection.matchlab.PROFILE['id']
                          if _CURRENT_MODEL.get() == 'matchlab' else selection.MODEL_VERSION),
        'candidates': candidates, 'squad': squad_rows,
        'club_squad': club_rows, 'role_performance': role_live_stats.report(rose, club_pool),
        'controls': controls, 'selection_note': selection_note,
        "shape": shape,
        "shape_avg": round(sum(s["ca"] for s in shape if s["ca"]) /
                           max(1, sum(1 for s in shape if s["ca"])), 1),
        "club": club, "team": "0x%x" % team_addr, "squad_size": len(squad),
        "xi_avg": xi_avg, "wage_bill": sum(p.wage or 0 for p in (club_pool if membership is not None else squad)),
        "squad_value": sum(p.value or 0 for p in (club_pool if membership is not None else squad)),
        "fee_cap": int(fee_cap), "wage_cap": int(wage_cap),
        "budget": budget, "club_reputation": our_rep,
        "market": {"nation": our_nation,
                   "nationalities": sorted(allowed) if allowed is not None else None},
        "human_clubs": human_clubs,
        "tactics": tactics,
        "shape_source": ("configured" if chosen.get("configured") else
                         "rose" if chosen is rose_entry else
                         "memory" if derived else "configuration"),
        "tactic_document": chosen.get("document"),
        "config_errors": config_errors,
        "shape_name": chosen["name"] if (chosen is rose_entry or derived) else None,
        "tactic_index": chosen["index"] if (chosen is rose_entry or derived) else None,
        "slots": slots, "buys": buys, "bargains": bargains,
        "reference_fee": int(reference_fee),
        "sells": sells, "loans": loans, "cover": cover, "loans_in": loans_in,
        "sale_income": sale_income,
        "depth": {"slots": len(analysis_shape), "filled": filled, "covered": covered,
                  "uncovered": [s["slot"] for s in slots if not s["cover_ok"]]},
        "wage_saved": sum(x["wage"] or 0 for x in sells + loans),
        "formation": formation,
        "table": table, "position": next((i + 1 for i, r in enumerate(table)
                                          if r.get("you")), None),
    }


# --------------------------------------------------------- instructions
def instructions(a):
    """Turn the analysis into things Rose Bot actually says.

    RULE FOR THIS FUNCTION, added 10 September 2026: say only what the tables
    beside it cannot. The clear-out table already lists every sale and loan with
    their ages, abilities and wages; the bargains table already lists the open
    market with fees and growth; the metric chips under each card already carry
    CA, PA, age, bid and wage. Repeating any of that here is not emphasis, it is
    noise, and it was making the panel twice as long as it needed to be.

    So: no sell cards, no loan cards, no bargain cards - those are tables. What
    is left is the reason. A table can show you that a slot is 8 below the
    divisional median; only prose can tell you that it is a hole rather than a
    weakness, and why this particular player fixes it.
    """
    if a.get("error"):
        return []
    d = a["depth"]
    out = [{
        "kind": "briefing",
        "title": "Rose Bot has taken over %s." % a["club"],
        "body": ("%s of %d in this division on XI quality, on %s a week. %s"
                 "Everything below is what I would do about it."
                 % (_ordinal(a["position"]), len(a["table"]),
                    _money(a["wage_bill"]),
                    ("%s of transfer budget and %s a week of wage headroom is what "
                     "there is to work with. " % (_money(a["budget"]["transfer_budget"]),
                                                  _money(a["budget"]["wage_headroom"])))
                    if a.get("budget") else "")),
        "metrics": {"Squad": a["squad_size"], "XI avg CA": a["xi_avg"],
                    "Covered": "%d/%d" % (d["covered"], d["slots"]),
                    "Wage bill": _money(a["wage_bill"]) + "/wk"},
    }]

    if a.get("human_clubs"):
        out.append({
            "kind": "briefing",
            "title": "%s off the table" % ", ".join(a["human_clubs"]),
            "body": ("Another manager runs %s, so %s not a market. A human does not sell "
                     "you his best player because the numbers add up, and a recommendation "
                     "you cannot act on is worse than none. Every player at %s is excluded "
                     "from the lists below."
                     % (" and ".join(a["human_clubs"]),
                        "they are" if len(a["human_clubs"]) > 1 else "it is",
                        "those clubs" if len(a["human_clubs"]) > 1 else "that club")),
            "metrics": {"Clubs excluded": len(a["human_clubs"])},
        })

    for s in a["buys"]:
        if not s.get("targets"):
            continue
        t = s["targets"][0]
        if s["need"] == "hole":
            head = ("No available player meets the attacking-position and data requirements for %s. Review the candidate explanations and your exclusions." % s["slot"])
        elif s["need"] == "no cover":
            head = ("%s is your only %s. One injury and the shape breaks — the "
                    "division carries a %.0f-ability backup there on average."
                    % (s["player"], s["slot"], s["league_median_backup"]))
        elif s["need"] == "thin":
            head = ("Behind %s at %s there is only %s, against a divisional backup "
                    "median of %.0f. That is a hole one injury deep."
                    % (s["player"], s["slot"], s["backup"], s["league_median_backup"]))
        elif s["need"] == "improve":
            head = ("Nobody in the division has a better %s than %s, but he is the weak "
                    "link in your own XI." % (s["slot"], s["player"]))
        else:
            head = ("Your %s is %.0f short of the divisional median."
                    % (s["slot"], -s["gap"]))
        ip_assignment, oop_assignment = t['phases']
        if 'role_opening' in s:
            if s['reference_name']:
                head = f"Compare {t['name']} with {s['reference_name']} at {s['slot']}."
            else:
                head = f"There is a vacancy at {s['slot']}."
        why = (f"His IP Meta is {t['meta']:.1f}. Familiarity is "
               f"{ip_assignment['familiarity']}/20 at {ip_assignment['position']} in possession and "
               f"{oop_assignment['familiarity']}/20 at {oop_assignment['position']} out of possession.")
        if t.get("resale", 100) < 100 and t.get("bid"):
            why += (" He is %d, so by the time you are done with him he is %d and worth "
                    "about %d%% of the fee — call %s of that %s gone for good."
                    % (t["age"], t["age_at_sale"], t["resale"],
                       _money(t["sunk"]), _money(t["bid"])))
        out.append({
            "kind": "depth" if s["depth_buy"] else "buy", "uid": t["uid"], "addr": t.get("addr"),
            "title": "%s %s (%s) — %s %s" % (
                "Sign" if (s["depth_buy"] or not t["club"]) else "Bid for", t["name"],
                t["club"] or "free agent",
                "cover at" if s["depth_buy"] else "to fix", s["slot"]),
            "body": "%s %s %s %s" % (head, why, _upgrade_line(t, s), _fee_hint(t)),
            "metrics": {"IP Meta": t["meta"], "CA": t["ca"], "PA": t["pa"], "Age": t["age"],
                        **({"Role Meta gain": 'Vacancy' if t['role_gain'] is None else f"{t['role_gain']:+.1f}"}
                           if 'role_gain' in t else {"CA gain": f"{t['improvement']:+d}"}),
                        "Grows to": t["projected"],
                        "Stored value": _money(t.get("bid")) if t.get("bid") != 0 else "free",
                        "Wage/wk": t.get("wage")},
            "alternatives": s["targets"][1:],
        })

    # Loans in: the best borrowable player for each weak slot.
    room = (a.get("budget") or {}).get("wage_headroom")
    for s in a["buys"]:
        lt = s.get("loan_targets") or []
        if not lt:
            continue
        t = lt[0]
        out.append({
            "kind": "loan-in", "uid": t["uid"], "addr": t.get("addr"),
            "title": "Loan in %s (%s) — %s %s" % (
                t["name"], t["club"], "cover at" if s["depth_buy"] else "to fix", s["slot"]),
            "body": ("He is %s's %s-best player by ability, which suggests a possible loan opportunity, "
                     "and at %d may benefit from games. Availability and any loan fee need checking in FM. "
                     "%s pay him %s a week; an unknown share may be requested "
                     "when you make the offer; Rose Bot assumes all of it%s. %s"
                     % (t["club"], _ordinal(t["club_rank"]), t["age"], t["club"],
                        _money(t["wage"]),
                        (", which your %s a week of wage headroom covers" % _money(room))
                        if room else "",
                        _upgrade_line_loan(t, s))),
            "metrics": {"IP Meta": t["meta"], "CA": t["ca"], "PA": t["pa"], "Age": t["age"],
                        "Wage/wk": t.get("wage"), "His club's": _ordinal(t["club_rank"])},
            "alternatives": lt[1:],
        })

    # No sell, loan or bargain cards: the clear-out and bargains tables carry all
    # three, player by player, with more detail than a card can hold. One line on
    # what the clear-out is worth is the only thing those tables do not say.
    if a["sells"] or a["loans"]:
        out.append({
            "kind": "summary",
            "title": "What the clear-out is worth",
            "body": ("%s and %s in the table above take %s a week off the wage bill and "
                     "raise about %s in fees. That is what pays for the signings."
                     % (_plural(len(a["sells"]), "sale"), _plural(len(a["loans"]), "loan"),
                        _money(a["wage_saved"]), _money(a["sale_income"]))),
            "metrics": {"Sales": len(a["sells"]), "Loans": len(a["loans"]),
                        "Fees raised": _money(a["sale_income"]),
                        "Wages freed": _money(a["wage_saved"]) + "/wk"},
        })
    return out


def _plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def _upgrade_line(t, s):
    """How he compares with what you have - today, and once he has grown.

    A prospect is often WORSE than the incumbent right now, so saying "+-4 on
    what you have" was both ugly and wrong. Say what he actually is.
    """
    if 'role_gain' in t:
        if t['role_gain'] is None:
            return "He meets the role requirements."
        return f"His current Role Meta is {t['role_gain']:+.1f} against {t['role_reference']}."
    now = t["improvement"]
    if t.get("ready") or now >= 0:
        line = "That is +%d on what you have there" % now
    else:
        line = ("He is %d short of what you have today" % -now)
    if t["growth"] >= 4:
        line += (", and about %d once he has grown into it, against the %d you have now."
                 % (round(t["projected"]), s["floor"]))
    else:
        line += "."
    return line


def _upgrade_line_loan(t, s):
    if 'role_gain' in t:
        return _upgrade_line(t, s)
    if s.get("need") == "hole":
        return "No available player passes the selection requirements for %s; review the candidate explanations before recruiting." % s["slot"]
    if s.get("depth_buy"):
        return ("He is the cover behind %s that the squad does not have (%d ability)."
                % (s.get("player") or "your first choice", t["ca"]))
    return "He is %d better than %s today." % (t["ca"] - (s.get("ca") or 0),
                                                s.get("player") or "what you have")


def _money(n):
    if not n:
        return "unknown"
    if n >= 1_000_000:
        return "£%.1fM" % (n / 1_000_000.0)
    if n >= 100_000:
        return "£%.0fK" % (n / 1_000.0)
    if n >= 1_000:
        return "£%.1fK" % (n / 1_000.0)
    return "£%d" % n


def _fee_hint(t):
    b = t.get("bid")
    if b == 0:
        return "He has no club, so there is no fee - only his wages."
    if not b:
        return "His transfer value is unavailable."
    if t["years_left"] is not None and t["years_left"] <= 1.0:
        return ("His stored transfer value is %s, and his deal expires in %.1f years - "
                "he may be free next summer." % (_money(b), t["years_left"]))
    return "The stored price is %s. Treat it as a guide; acceptance and the negotiated fee are unverified." % _money(b)


def _ordinal(n):
    if not n:
        return "unplaced"
    return "%d%s" % (n, "th" if 11 <= n % 100 <= 13
                     else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))
