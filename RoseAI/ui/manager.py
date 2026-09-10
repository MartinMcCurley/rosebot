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

import engine
import fm26
import tactic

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


def familiarity(p, positions):
    """Best positional rating the player has for this slot, 1..20 (20 = natural)."""
    return max((p.positions.get(x, 0) for x in positions), default=0)


def _fam_factor(fam):
    if fam >= 20:
        return 1.00
    if fam >= 17:
        return 0.96
    if fam >= 13:
        return 0.89
    if fam >= 10:
        return 0.80
    if fam >= 5:
        return 0.68
    return 0.50


def slot_position(slot):
    """The FM position code this slot is scored as.

    The first entry of a slot's eligible list is always the position the slot
    actually is - DCL is a DC, WBL is a WBL, AML is an AML - and the rest are
    the positions a player can cover it from.
    """
    return slot[3][0]


def slot_fit(p, slot):
    """What this player is worth to the match engine in this slot, 0-100.

    Two parts: the meta score for the position (see engine.meta_score) and the
    positional-familiarity discount. Dropping from Natural to Accomplished
    costs roughly the equivalent of 1.5 Pace, and in FM26 it is charged twice
    because the in-possession and out-of-possession phases are rated apart.
    """
    return engine.meta_score(p, slot_position(slot)) * _fam_factor(
        familiarity(p, slot[3]))


def slot_rating(p, slot):
    """What picks the team: the meta score, with ability only as a tiebreak.

    This is a deliberate reversal. Ranking used to be current ability times a
    role-profile nudge of at most ten per cent, because ranking on role profile
    alone once had Kieran Tierney as third-choice cover. The reason that failed
    is that the old role profiles were opinion - weighted means over attributes
    like Crossing, Marking and Decisions that the match engine does not reward.

    The meta score is measured rather than judged, and it is deliberately
    independent of CA: FM spends current ability evenly across attributes that
    win matches and attributes that do nothing, so two players on the same CA
    are not worth the same in a match. That is the whole point. CA is added at
    a thousandth of a point so it only separates players the meta score cannot.

    Watch this one. If it starts putting academy players ahead of internationals
    the compression in the meta score is the cause, not the weights.
    """
    return slot_fit(p, slot) + (p.ca or 0) * 0.001


# ---------------------------------------------------------- depth chart
def depth_chart(squad, levels=DEPTH_TARGET):
    """Who is first choice, second choice, third choice in every slot.

    Filled level by level; within a level the scarcest slot picks first, so a
    lone goalkeeper is not spent covering midfield. A player holds one place.
    """
    used = set()
    chart = {sid: [] for sid in SLOT_IDS}
    for level in range(max(levels, KEEPER_DEPTH)):
        thresh = 15 if level == 0 else 11
        order = sorted(
            range(len(SHAPE)),
            key=lambda i: sum(1 for p in squad
                              if p.uid not in used and eligible(p, SHAPE[i][3], thresh)))
        for i in order:
            slot = SHAPE[i]
            want = KEEPER_DEPTH if slot[3] == ["GK"] else levels
            if len(chart[slot[0]]) >= want or level >= want:
                continue
            best, score = None, -1.0
            for p in squad:
                if p.address in used or not eligible(p, slot[3], thresh):
                    continue
                f = slot_rating(p, slot)
                if f > score:
                    best, score = p, f
            if best is not None:
                used.add(best.address)
                chart[slot[0]].append((best, round(slot_fit(best, slot), 2)))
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
    ahead = [p for p, _ in chart.get(slot[0], [])]
    bar = max([p.pa or 0 for p in ahead], default=0)
    best, score = None, -1.0
    for p in pool:
        if p.address in used or not p.name or not attributes_loaded(p):
            continue
        if not eligible(p, slot[3], 10):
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


def best_slot_for(p):
    """The slot this player is worth most in, however crowded it already is."""
    best, score = None, -1.0
    for slot in SHAPE:
        if not eligible(p, slot[3], 10):
            continue
        f = slot_rating(p, slot)
        if f > score:
            best, score = slot, f
    if best is None:                       # nothing natural: fall back on raw fit
        best = max(SHAPE, key=lambda s: slot_rating(p, s))
    return best, round(slot_fit(p, best), 2)


def shape_xi(squad, rose=None, today=None, pool=None):
    """First choice, backup, and the prospect who is the future, per slot.

    The third name is new. Two deep is a squad that can play this season; it
    says nothing about the season after next, and Rose Bot was selling the
    answer to that question because he sat outside the top two. `rose` and
    `today` are optional so the function still works without a live attach -
    without them there is no age, so there are no prospects.
    """
    chart, used = depth_chart(squad)

    def age_of(p):
        if not (today and p.dob):
            return None
        return today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))

    project = rose.project if rose else (lambda ca, pa, age: ca)
    pool = pool if pool is not None else squad
    out = []
    for sid, ip, op, positions, role, xi_, yi_, xo_, yo_ in SHAPE:
        rank = chart[sid]
        pl, sc = rank[0] if rank else (None, 0)
        bk, bsc = rank[1] if len(rank) > 1 else (None, 0)
        out.append({
            "slot": sid, "in_poss": ip, "out_poss": op, "role": role,
            "x_ip": xi_, "y_ip": yi_, "x_op": xo_, "y_op": yo_,
            "uid": pl.uid if pl else None,
            "addr": "0x%x" % pl.address if pl else None,
            "name": pl.name if pl else None,
            "ca": pl.ca if pl else 0, "pa": pl.pa if pl else 0,
            "wage": pl.wage if pl else None,
            "value": (pl.value or 0) if pl else 0,
            "meta": round(sc, 1) if pl else 0,
            "role_score": round(engine.role_score(pl, role), 1) if pl else 0,
            "pressure": pl.attributes.get("Pressure") if pl else None,
            "professionalism": pl.attributes.get("Professionalism") if pl else None,
            "flags": engine.filter_fails(pl) if pl else [],
            "fam": familiarity(pl, positions) if pl else 0,
            "positions": "/".join(pl.natural_positions) if pl else "",
            "backup_uid": bk.uid if bk else None,
            "backup_addr": "0x%x" % bk.address if bk else None,
            "backup": bk.name if bk else None,
            "backup_ca": bk.ca if bk else 0,
            "backup_fam": familiarity(bk, positions) if bk else 0,
            "backup_meta": round(bsc, 1) if bk else 0,
            "backup_score": round(engine.role_score(bk, role), 1) if bk else 0,
            "cover_ok": real_cover(pl.ca if pl else 0, bk.ca if bk else 0),
            "third": rank[2][0].name if len(rank) > 2 else None,
            "third_ca": rank[2][0].ca if len(rank) > 2 else 0,
        })
        pr, proj = (prospect_for(SHAPE_BY_ID[sid], pool, chart, used, age_of, project)
                    if today else (None, 0))
        if pr:
            used.add(pr.address)         # he is spoken for; not a sale
        out[-1].update({
            "prospect": pr.name if pr else None,
            "prospect_uid": pr.uid if pr else None,
            "prospect_addr": "0x%x" % pr.address if pr else None,
            "prospect_ca": pr.ca if pr else 0,
            "prospect_pa": pr.pa if pr else 0,
            "prospect_age": age_of(pr) if pr else None,
            "prospect_meta": round(slot_fit(pr, SHAPE_BY_ID[sid]), 1) if pr else 0,
            "prospect_projected": round(proj, 1) if pr else 0,
            # the ceiling he has to beat to count as the future here
            "prospect_bar": max([p.pa or 0 for p, _ in rank], default=0),
            "prospect_note": None if pr else (
                "nobody at the club under %d clears a ceiling of %d"
                % (FUTURE_MAX_AGE, max([p.pa or 0 for p, _ in rank], default=0))),
        })
    return out


# ------------------------------------------------------- can we sign him
# Rose Bot recommending Lamine Yamal to Celtic is not a scouting error, it is
# a missing constraint. FM works out whether a player is interested at the
# moment you approach him, so there is no "would join" flag sitting in the save
# to read. Every input to that decision is readable, though, and two of them
# only became readable when the person attributes at +760 were decoded.

REP_STRETCH = 900         # how far above the club's own level is still gettable
REP_IMPOSSIBLE = 1800     # beyond this he does not take the call
AMBITION_HIGH = 15
LOYALTY_STUCK = 18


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


def signable(p, bid, our_rep, budget, years_left=None):
    """Could this club actually sign him? Returns (ok, reason).

    Four gates, cheapest first. None of them is a judgement about how good he
    is - that is the rating's job - they are about whether the transfer could
    happen at all.
    """
    if budget:
        if bid and bid > budget["transfer_budget"]:
            return False, ("costs about %s against a %s transfer budget"
                           % (_money(bid), _money(budget["transfer_budget"])))
        wage = p.wage or 0
        if wage > budget["wage_headroom"]:
            return False, ("earns %s a week against %s of wage headroom"
                           % (_money(wage), _money(budget["wage_headroom"])))
    rep = p.reputation_current or 0
    if our_rep and rep > our_rep + REP_IMPOSSIBLE:
        return False, ("reputation %s against the club's %s - he would not take "
                       "the call" % (f"{rep:,}", f"{our_rep:,}"))
    amb = p.attributes.get("Ambition")
    if (our_rep and rep > our_rep + REP_STRETCH and amb and amb >= AMBITION_HIGH):
        return False, ("reputation %s and ambition %d - a step down he would not "
                       "take" % (f"{rep:,}", amb))
    loy = p.attributes.get("Loyalty")
    if loy and loy >= LOYALTY_STUCK and (years_left or 0) >= 2:
        return False, ("loyalty %d with %.1f years still to run - he is not "
                       "leaving" % (loy, years_left))
    return True, None


# --------------------------------------------------------- recruitment
def value_score(gain, bid, reference_fee):
    """Ability gained per pound, on a scale a human can read.

    A free transfer keeps all of its gain. A player costing the reference fee
    keeps half. One costing four times it keeps a fifth. This is deliberately
    club-relative: "cheap" for Celtic is not "cheap" for Real Madrid, and the
    reference is set from what the club's own best player is worth.
    """
    return gain / (1.0 + max(0, bid or 0) / max(reference_fee, 1))


def candidate(p, row, slot, floor, age, rose, reference_fee, top_wage):
    """Score one possible signing for one slot of the shape.

    Four things, kept separate so the UI can show why: what he fixes today
    (upgrade), what he grows into (growth), what the world is charging for him
    (surplus, and the fee), and what the fee will be worth when you are finished
    with him (resale). That last one was missing, which is why 29-year-olds were
    coming out level with 24-year-olds at the same price.
    """
    bid = _bid(p.value or 0, row["years_left"])
    projected = row["projected"]
    upgrade = p.ca - floor                       # better than what you have, now
    growth = max(0.0, projected - p.ca)          # and better again in three years
    # what the XI is worth once he has developed
    gain = max(0.0, projected - floor)
    vs = value_score(gain, bid, reference_fee)
    expiring = 8 if (row["years_left"] is not None and row["years_left"] <= 1.5) else 0
    wage_hit = (p.wage or 0) / max(top_wage, 1) * 12.0
    fit = slot_fit(p, slot)

    # Resale. Signing a 29-year-old is not the same transaction as signing a
    # 24-year-old at the same price: by the time you are done with him the fee
    # is gone and the wage has run for three years. Only the part of the fee you
    # will never see again is a real cost, so charge that rather than the whole
    # bid, and charge it against what a signing at this club normally costs.
    keeps = resale_fraction(age + RESALE_HORIZON)
    sunk = (bid or 0) * (1.0 - keeps)
    sunk_hit = sunk / max(reference_fee, 1) * 8.0

    score = (vs * 1.6                 # ability per pound is the point of the exercise
             + upgrade * 0.7          # but he still has to help this season
             + growth * 0.8           # and headroom is what Martin is shopping for
             + (row["surplus"] or 0) * 0.35
             + fit * 0.4
             + expiring
             - wage_hit
             - sunk_hit)
    return {
        "uid": p.uid, "address": p.address, "addr": "0x%x" % p.address,
        "name": p.name, "club": p.club, "ca": p.ca, "pa": p.pa,
        "age": age, "wage": p.wage, "value": p.value or 0, "bid": bid,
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
        "meta": round(engine.meta_score(p, slot_position(slot)), 1),
        "pressure": p.attributes.get("Pressure"),
        "professionalism": p.attributes.get("Professionalism"),
        "ambition": p.attributes.get("Ambition"),
        "loyalty": p.attributes.get("Loyalty"),
        "flags": engine.filter_fails(p),
        "fit": round(fit, 1),
        "fam": familiarity(p, slot[3]),
        "score": round(score, 2),
        "prospect": age <= PROSPECT_MAX_AGE and growth >= 6,
    }


# ------------------------------------------------------------- analysis
def analyse(rose, team_addr, game_year=2032, max_targets=3, tactic_index=None):
    players = rose.players
    today = rose.today(game_year)

    def age_of(p):
        if not p.dob:
            return None
        return today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))

    squad = [p for p in players if p.team_addr == team_addr]
    if not squad:
        return {"error": "no players found for that team"}
    comp = squad[0].comp_addr
    club = squad[0].club

    # ---- the shape, read from the game rather than configured
    def fit_of(shape):
        """How well this squad fills a shape: the meta score of its best eleven."""
        used, total = set(), 0.0
        for slot in shape:
            best, val = None, -1.0
            for p in squad:
                if p.address in used or not attributes_loaded(p):
                    continue
                if not eligible(p, slot[3], 10):
                    continue
                v = slot_fit(p, slot)
                if v > val:
                    best, val = p, v
            if best is not None:
                used.add(best.address)
                total += val
        return total / max(1, len(shape))

    tactics, chosen = [], None
    try:
        tactics = tactic.rank_tactics(rose, team_addr, squad, fit_of)
        usable = [t for t in tactics if t["usable"]]
        if tactic_index is not None:
            chosen = next((t for t in usable if t["index"] == tactic_index), None)
        if chosen is None and usable:
            chosen = usable[0]          # best fit, since FM does not say which is live
    except Exception as exc:            # reading is best effort, never fatal
        tactics = [{"error": str(exc)}]
    derived = None
    if chosen:
        for t in tactic.for_team(rose, team_addr):
            if t["index"] == chosen["index"]:
                derived = tactic.derive_shape(t)
                break
    use_shape(derived or DEFAULT_SHAPE)
    for t in tactics:
        t["active"] = bool(chosen and t.get("index") == chosen["index"] and derived)

    rivals = collections.defaultdict(list)
    for p in players:
        if p.comp_addr == comp and p.team_addr and p.team_addr != team_addr:
            rivals[p.team_addr].append(p)

    chart, used = depth_chart(squad)
    rival_charts = {t: depth_chart(sq)[0] for t, sq in rivals.items()}

    # The third name in each position, claimed before the clear-out runs so it
    # cannot sell him. Rose Bot was recommending exactly that: a 19-year-old with
    # a higher ceiling than either man ahead of him is outside the top two, and
    # outside the top two used to mean sell.
    # Everyone at the club, not just the senior team: the prospects are in the
    # B team and the under-21s, which are their own db::TEAM objects.
    club_pool = [p for p in players if p.club and p.club == club]
    futures = {}
    for slot in SHAPE:
        pr, proj = prospect_for(slot, club_pool, chart, used, age_of, rose.project)
        if pr:
            used.add(pr.address)
            futures[pr.address] = (slot, proj)

    # ------------------------------------------------ slot by slot
    firsts = [chart[sid][0][0].ca for sid in SLOT_IDS
              if chart[sid] and chart[sid][0][0].ca > 0]
    xi_avg = round(sum(firsts) / len(firsts), 1) if firsts else 0

    slots = []
    for sid, ip, op, positions, role, *_ in SHAPE:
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
            "positions": positions,
            "player": first.name if first else None,
            "uid": first.uid if first else None,
            "addr": "0x%x" % first.address if first else None,
            "ca": my_ca, "pa": first.pa if first else 0,
            "age": age_of(first) if first else None,
            "wage": first.wage if first else None,
            "meta": round(rank[0][1], 1) if rank else 0,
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

    # ------------------------------- who is surplus, and what to do with him
    n_keepers = sum(1 for p in squad if p.positions.get("GK", 0) >= 15)
    loans, sells, cover = [], [], []
    for p in club_pool:
        if p.address in futures:
            slot, proj = futures[p.address]
            cover.append({
                "uid": p.uid, "addr": "0x%x" % p.address, "name": p.name,
                "ca": p.ca, "pa": p.pa, "age": age_of(p), "wage": p.wage,
                "value": p.value or 0, "slot": slot[0], "role": slot[4],
                "fit": round(slot_fit(p, slot), 1),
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
        slot, fit = best_slot_for(p)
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
            "slot": sid, "role": slot[4], "fit": fit,
            "blocked_by": bar_name, "bar": bar,
            "projected": round(proj, 1), "headroom": headroom,
            "short_by": round(bar - p.ca, 1),
            "expiry": str(p.contract_expiry) if p.contract_expiry else None,
            "positions": "/".join(p.natural_positions) or "-",
        }
        is_keeper = p.positions.get("GK", 0) >= 15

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

    needs = sorted([s for s in slots if s["need"] != "ok"],
                   key=lambda s: -s["severity"])[:4]
    # "Cheap" is relative to what this club can raise: a quarter of the money
    # actually available, so a 5,000,000 budget prices a signing against
    # 1,250,000 rather than against the squad's most expensive asset.
    reference_fee = max(fee_cap * 0.25, 250_000)
    buys = []
    claimed = set()
    for s in needs:
        depth_buy = s["need"] in ("no cover", "thin")
        floor = (max(s["backup_ca"], round(xi_avg - 20)) if depth_buy else s["ca"])
        min_gain = 3 if depth_buy else MIN_UPGRADE
        cands = []
        for p in players:
            if p.team_addr == team_addr or not p.name or p.ca <= 0:
                continue
            if p.club in human_club_set:
                continue                   # another manager's club is not a market
            if not eligible(p, s["positions"], 18) or not attributes_loaded(p):
                continue
            age = age_of(p)
            if age is None or age > BUY_MAX_AGE:
                continue
            row = scored.get(p.address)
            if not row:
                continue
            ok, _why = signable(p, _bid(p.value or 0, row["years_left"]),
                                our_rep, budget, row["years_left"])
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
            needed = min_gain + max(0, age - 27) * 2
            ready = p.ca - floor >= needed
            prospect = (age <= PROSPECT_MAX_AGE
                        and row["projected"] - floor >= min_gain + 4)
            if not (ready or prospect):
                continue
            c = candidate(p, row, SHAPE_BY_ID[s["slot"]], floor, age, rose,
                          reference_fee, top_wage)
            c["ready"] = ready
            cands.append(c)
        cands.sort(key=lambda c: -c["score"])
        cands = [c for c in cands if c["address"] not in claimed]
        for c in cands[:max_targets]:
            claimed.add(c["address"])
        s = dict(s)
        s["depth_buy"] = depth_buy
        s["floor"] = floor
        s["targets"] = cands[:max_targets]
        buys.append(s)

    # ---- the open market: the best value in the game for this shape, whether
    # or not the position is currently a weakness. This is the "low value, high
    # potential" list rather than the "fix my worst slot" list.
    bargains = []
    floor = xi_avg - 10
    for p in players:
        if p.team_addr == team_addr or not p.name or p.ca <= 0:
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
        ok, _why = signable(p, _bid(p.value or 0, row["years_left"]),
                            our_rep, budget, row["years_left"])
        if not ok:
            continue
        # the slot he is worth most in, not the first one he happens to qualify for
        slot = None
        best = -1.0
        for sl in SHAPE:
            if not eligible(p, sl[3], 18):
                continue
            v = slot_rating(p, sl)
            if v > best:
                slot, best = sl, v
        if slot is None:
            continue
        c = candidate(p, row, slot, floor, age, rose, reference_fee, top_wage)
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

    shape = shape_xi(squad, rose, today, club_pool)
    try:
        formation = tactic.verify(rose, team_addr, SHAPE)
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
    return {
        "shape": shape,
        "shape_avg": round(sum(s["ca"] for s in shape if s["ca"]) /
                           max(1, sum(1 for s in shape if s["ca"])), 1),
        "club": club, "team": "0x%x" % team_addr, "squad_size": len(squad),
        "xi_avg": xi_avg, "wage_bill": sum(p.wage or 0 for p in squad),
        "squad_value": sum(p.value or 0 for p in squad),
        "fee_cap": int(fee_cap), "wage_cap": int(wage_cap),
        "budget": budget, "club_reputation": our_rep,
        "human_clubs": human_clubs,
        "tactics": tactics,
        "shape_source": "memory" if derived else "configuration",
        "shape_name": (chosen or {}).get("name") if derived else None,
        "tactic_index": (chosen or {}).get("index") if derived else None,
        "slots": slots, "buys": buys, "bargains": bargains,
        "reference_fee": int(reference_fee),
        "sells": sells, "loans": loans, "cover": cover,
        "sale_income": sale_income,
        "depth": {"slots": len(SHAPE), "filled": filled, "covered": covered,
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
            head = ("Nobody in your squad can play %s at all. That is a hole in the "
                    "shape, not a weakness." % s["slot"])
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
        why = ("He scores %.0f out of 100 to the match engine in that position and is a "
               "%d/20 there, so nothing is lost playing him out of position."
               % (t["meta"], t["fam"]))
        if t["fam"] < 20:
            why = ("He scores %.0f out of 100 to the match engine there, though at %d/20 "
                   "in the position he is not a natural — and dropping off Natural is "
                   "charged twice in FM26, once in each phase."
                   % (t["meta"], t["fam"]))
        if t.get("resale", 100) < 100 and t.get("bid"):
            why += (" He is %d, so by the time you are done with him he is %d and worth "
                    "about %d%% of the fee — call %s of that %s gone for good."
                    % (t["age"], t["age_at_sale"], t["resale"],
                       _money(t["sunk"]), _money(t["bid"])))
        out.append({
            "kind": "depth" if s["depth_buy"] else "buy", "uid": t["uid"], "addr": t.get("addr"),
            "title": "%s %s (%s) — %s %s" % (
                "Sign" if s["depth_buy"] else "Bid for", t["name"], t["club"],
                "cover at" if s["depth_buy"] else "to fix", s["slot"]),
            "body": "%s %s %s %s" % (head, why, _upgrade_line(t, s), _fee_hint(t)),
            "metrics": {"Meta": t["meta"], "CA": t["ca"], "PA": t["pa"], "Age": t["age"],
                        "Upgrade": ("+%d now" % t["improvement"]) if t["improvement"] >= 0
                                   else ("%d now" % t["improvement"]),
                        "Grows to": t["projected"],
                        "Bid": _money(t.get("bid")),
                        "Wage/wk": t.get("wage")},
            "alternatives": s["targets"][1:],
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


def _bid(value, years_left):
    """What it should take to prise him away.

    FM rarely sells at valuation. A player who is not listed usually costs
    around 1.5x his value, more if he is central to his club, less as his
    contract runs down.
    """
    if not value:
        return None
    mult = 1.5
    if years_left is not None:
        if years_left <= 1.0:
            mult = 0.6
        elif years_left <= 2.0:
            mult = 1.1
        elif years_left >= 4.0:
            mult = 1.8
    return int(round(value * mult / 100_000.0) * 100_000)


def _money(n):
    if not n:
        return "unknown"
    if n >= 1_000_000:
        return "£%.1fM" % (n / 1_000_000.0)
    if n >= 1_000:
        return "£%.0fK" % (n / 1_000.0)
    return "£%d" % n


def _fee_hint(t):
    v, b = t.get("value"), t.get("bid")
    if not v:
        return "FM has no valuation on him, so the fee is anyone's guess."
    if t["years_left"] is not None and t["years_left"] <= 1.0:
        return ("Valued at %s, but his deal expires in %.1f years — open around %s "
                "and be ready to walk; he may be free next summer."
                % (_money(v), t["years_left"], _money(b)))
    return ("Valued at %s. Clubs rarely sell at valuation, so open around %s and "
            "expect to settle near %s." % (_money(v), _money(b), _money(int(b * 1.15))))


def _ordinal(n):
    if not n:
        return "unplaced"
    return "%d%s" % (n, "th" if 11 <= n % 100 <= 13
                     else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))
