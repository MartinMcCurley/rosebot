"""FM26 db::ACTUAL_PLAYER memory layout - discovered 2026-09-09.

HOW THIS WAS FOUND (so it can be redone after an FM patch)
----------------------------------------------------------
game_plugin.dll (the 491 MB native SI core inside the Unity shell) ships with
MSVC RTTI intact. Every polymorphic class leaves a mangled type name in the
data section, and from a type name you can reach its vtable:

    TypeDescriptor        = name_address - 16
    CompleteObjectLocator = found by searching .rdata for the TD's RVA
    vtable                = (address holding the COL pointer) + 8

Every live object of that class starts with that vtable pointer, so one
aligned heap scan enumerates all instances. db::ACTUAL_PLAYER yields ~124k
records at a fixed 968-byte stride. Nothing here was found by Cheat-Engine
style value narrowing, and none of it needs a value to change in-game.

Re-run agent/jobs/job05_vtables.py after a patch to recover the vtable, then
job07/job08 to re-confirm the offsets below.

SCALE
-----
Attributes are stored 1..100, NOT 1..20. displayed = max(1, round(raw / 5)).
Only ~47% of stored values are exact multiples of 5, so FM tracks genuine
sub-precision that the UI rounds away. Reading raw gives you resolution the
game itself hides.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

MODULE = "game_plugin.dll"
CLASS = "db::ACTUAL_PLAYER"

RECORD_SIZE = 968

# --- offsets within the record ------------------------------------------
OFF_POSITIONS = 336      # 15 x u8, 1..20 (20 = natural)
LEN_POSITIONS = 15
OFF_ATTRIBUTES = 351     # 54 x u8, 1..100
LEN_ATTRIBUTES = 54
OFF_PERSON = 760         # 8 x u8, 1..20 - the person attributes
LEN_PERSON = 8
OFF_HEIGHT_CM = 558      # u8/u16
OFF_DATE_STAMP = 932     # u32 packed (year<<16)|day_of_year - the CURRENT in-game
                         # date, stamped on about a third of records. The mode
                         # across the squad gives today's date for free, which
                         # is how engine.py avoids a whole-heap scan for it.
OFF_DOB = 784            # u32, (year << 16) | day_of_year
OFF_REP_HOME = 606       # u16
OFF_REP_CURRENT = 608    # u16
OFF_REP_WORLD = 610      # u16
OFF_CA = 612             # u16, 0..200
OFF_PA = 614             # u16, 0..200
OFF_VALUE = 564          # u32, transfer value in the save's currency
                         # ...and the ASKING PRICE: FM26's Hidden > Asking Price
                         # column matched +564 within 2% for 14 of 14 players on
                         # 11 Sept 2026 (the display rounds to 500 / 5,000 / 25,000)
OFF_NATION = 752         # -> db::NATION, the player's nationality. 3,000 of 3,000
                         # players point at an object with the same vtable as
                         # CLUB+216. The only NATION pointer in the record, so a
                         # second nationality is not stored here.
OFF_UID = 660            # u32 unique id (repeated at 664)
OFF_UID2 = 664
OFF_FIRST_NAME = 728     # ptr -> obj; [obj+0] -> (string record + 12)
OFF_LAST_NAME = 736      # same, for the surname
OFF_COMMON_NAME = 744    # display name ("Vinícius Júnior"); null for most players
OFF_TEAM_PTR = 304       # pointer to this player's db::TEAM (his CURRENT club)
OFF_CONTRACT_PTR = 816   # pointer to this player's db::FULL_CONTRACT
OFF_FAVOURITE_CLUB = 912 # a db::CLUB, but NOT the club he plays for - see note

# db::FULL_CONTRACT, 200 bytes, 144,357 instances
CONTRACT_SIZE = 200
OFF_C_WAGE = 32          # u32, weekly wage in the save's currency
OFF_C_EXPIRY = 72        # u32, packed (year << 16) | day_of_year, same as DOB

# db::HUMAN_NON_PLAYER - the human managers. Names sit at different offsets from
# players, and the club is reached through the manager's own employment contract:
#   +80  first name        +88 surname
#   +168 -> db::FULL_CONTRACT, whose +16 -> db::TEAM  (the club he manages)
OFF_M_FIRST_NAME = 80
OFF_M_LAST_NAME = 88
OFF_M_CONTRACT = 168
OFF_C_TEAM = 16          # employing team on a db::FULL_CONTRACT
OFF_MC_TEAM = OFF_C_TEAM

# db::TEAM, 184-byte stride. Reached from the player at +304. Confirmed by RTTI:
# reading the vtable of that object and resolving it through the
# CompleteObjectLocator returns "db::TEAM".
TEAM_SIZE = 184
OFF_T_CLUB = 48          # -> db::CLUB
OFF_T_COMP = 80          # -> db::COMP (the league; teams sharing it are rivals)
OFF_T_STADIUM = 120      # -> db::STADIUM

# db::CLUB, 368-byte stride, 46,413 instances
CLUB_SIZE = 368
OFF_CL_NATION = 216      # -> db::NATION
OFF_CL_CITY = 248        # -> db::CITY
OFF_CL_NAME = 256        # FM's SHORT name, <= ~7 chars: RAN, MCI, ARS, Celtic
OFF_CL_STADIUM = 320     # -> db::STADIUM
OFF_CL_FINANCE = 336     # -> db::CLUB_FINANCE

# db::NATION. Text fields are one pointer to a u32 length and UTF-8 bytes; read
# them with read_text, not read_name (which follows one more hop). Found
# 11 Sept 2026: England/ENG/English, Scotland/SCO/Scottish, Italy/ITA/Italian.
OFF_N_NAME = 24          # "England"
OFF_N_CODE = 40          # "ENG"
OFF_N_NATIONALITY = 48   # "English"

# db::CLUB_FINANCE. Decoded 2026-09-10 against Celtic's Recruitment Budgets
# screen: transfer budget 5,000,000 (current and original, spent 0), wage
# budget showing 25,000 p/w available against 658,000 p/w committed.
#   +1996  transfer budget remaining      read 5,000,000
#   +2000  transfer budget as granted     read 5,000,000
#   +2064  wage budget ceiling, p/w       read   683,208
#   +2076  wage bill committed, p/w       read   658,208
# 683,208 - 658,208 = 25,000, which is the figure the screen calls "Available",
# so the decode is confirmed rather than assumed. All four are u32 in the
# save's currency. A third copy of the transfer budget sits at +2012 and a
# second copy of the ceiling at +2112; neither is used.
OFF_FIN_TRANSFER = 1996
OFF_FIN_TRANSFER_ORIGINAL = 2000
OFF_FIN_WAGE_CEILING = 2064
OFF_FIN_WAGE_COMMITTED = 2076
FINANCE_SPAN = 2304      # enough of the object to cover all four

# WARNING: player +912 also points at a db::CLUB and looks like the answer, but
# is not. Two players at the same club give DIFFERENT clubs there (it is a
# favourite or youth club). The real affiliation goes through +304 -> db::TEAM.
# Bellingham -> RM and Haaland -> BVB via +912 made it look convincing.

# Wage and contract expiry live in the db::FULL_CONTRACT object reached from +816.
#
# Transfer VALUE *is* stored, at +564. An earlier search concluded it was not,
# because it looked for Genie Scout's displayed 32,566,530 as an exact match and
# the stored figure is 32,566,534 - four units out. Verified on 14 players: two
# against Genie Scout's own figure (one exact, one out by 4) and twelve against
# the range FM shows in its squad view, all twelve inside.
#
# FM displays a RANGE around this number, wide for cheap players and narrow for
# expensive ones (roughly value/3 to value*2 at £100k, value/1.1 to value*1.02 at
# £30m), collapsing to a single figure when both ends round the same way.

# --- the tactic ---------------------------------------------------------
# Found by RTTI in the same way as everything else. Only clubs where a human
# has created a tactic have one of these, which is itself a useful signal: in
# a save with three human managers, only Rose Bot's Celtic had a populated
# array. Full walk-through in agent/done/job80-83 and CLAUDE.md.
TACTICS_ARRAY_VT_RVA = 0x4590e48   # TACTICS_CREATOR_ARRAY vtable, this build
OFF_TA_VEC = 0x20        # begin / end / cap of vector<TACTICS_CREATOR*>
OFF_TA_TEAM = 0x40       # -> db::TEAM, the club these tactics belong to
OFF_TC_VEC = 0x08        # inside TACTICS_CREATOR: begin/end/cap of vector<SLOT*>
TACTIC_SLOT_SIZE = 0x30  # allocated 0x40 apart
OFF_TS_COL = 0x28        # u16, one bit set; bit order is left to right
OFF_TS_LINE = 0x2A       # u16, 0x20 = keeper; outfield lines in bit order, back to front
OFF_TS_A = 0x2C          # u8, 0x02 in every tactic seen
OFF_TS_B = 0x2D          # u8, 1..7 - NOT DECODED, do not present it as a role
OFF_TS_C = 0x2E          # u8, 0x01 in every tactic seen
OFF_TS_D = 0x2F          # u8, 0 or 1 - NOT DECODED
TACTIC_GK_LINE = 0x20

# The grid is proven: Celtic decodes to 3-4-3 with one keeper and no striker,
# matching the tactics screen. B and D are not. They span 1..7, far too small
# for FM's role list, and two saved 3-4-3s differ in them only in defence and
# midfield. To crack them, change one role in-game and diff the same slot.

# --- position slots -----------------------------------------------------
# Verified two ways: slot 1 has ZERO naturals across 124,058 players (nobody
# is a natural Sweeper in a modern DB), and the left/right pairs come out
# symmetric (ML 3,575 vs MR 3,719; WBL 3,779 vs WBR 2,772).
POSITIONS = [
    "GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC",
    "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR",
]

# --- attribute columns --------------------------------------------------
# All 54 confirmed against five labelled players (2 goalkeepers, a centre-back,
# a defender RLC and a striker). 193 attribute values were checked against the
# FM UI and Genie Scout with zero mismatches on the 51 columns that solved by
# direct constraint; the final three fell out by elimination (see NOTE below).
ATTRIBUTES = [
    "Crossing",          # a00
    "Dribbling",         # a01
    "Finishing",         # a02
    "Heading",           # a03
    "LongShots",         # a04
    "Marking",           # a05
    "OffTheBall",        # a06
    "Passing",           # a07
    "PenaltyTaking",     # a08
    "Tackling",          # a09
    "Vision",            # a10
    "Handling",          # a11
    "AerialReach",       # a12
    "CommandOfArea",     # a13
    "Communication",     # a14
    "Kicking",           # a15
    "Throwing",          # a16
    "Anticipation",      # a17
    "Decisions",         # a18
    "OneOnOnes",         # a19
    "Positioning",       # a20
    "Reflexes",          # a21
    "FirstTouch",        # a22
    "Technique",         # a23
    "LeftFoot",          # a24
    "RightFoot",         # a25
    "Flair",             # a26  (see NOTE)
    "Corners",           # a27
    "Teamwork",          # a28  (see NOTE)
    "WorkRate",          # a29
    "LongThrows",        # a30
    "Eccentricity",      # a31
    "RushingOut",        # a32
    "TendencyToPunch",   # a33
    "Acceleration",      # a34
    "FreeKicks",         # a35
    "Strength",          # a36
    "Stamina",           # a37
    "Pace",              # a38
    "JumpingReach",      # a39
    "Leadership",        # a40
    "Dirtiness",         # a41
    "Balance",           # a42
    "Bravery",           # a43
    "Consistency",       # a44
    "Aggression",        # a45  (see NOTE)
    "Agility",           # a46
    "ImportantMatches",  # a47
    "InjuryProneness",   # a48
    "Versatility",       # a49
    "NaturalFitness",    # a50
    "Determination",     # a51
    "Composure",         # a52
    "Concentration",     # a53
]
assert len(ATTRIBUTES) == LEN_ATTRIBUTES
assert len(POSITIONS) == LEN_POSITIONS

# NOTE on a26 / a28 / a45 (Flair, Teamwork, Aggression)
# The other 51 columns solved by direct constraint across all five players.
# These three were forced by elimination: 4 of 5 players agree for Flair and
# Aggression, 3 of 5 for Teamwork, and no other permutation of the three comes
# close (11/15 vs 8/15 for the next best). The disagreements are all on values
# read off screenshots by eye - Gary Robinson (Aggression, Flair, Teamwork) and
# Txomin Martinez (Teamwork). Memory predicts Robinson is Aggression 13,
# Flair 1, Teamwork 14 and Martinez is Teamwork 9. Worth a spot-check in-game.

# --- person attributes ------------------------------------------------
# The 54-byte block carries only five of FM's thirteen hidden attributes. The
# other eight belong to the PERSON rather than the player, which is why staff
# have them too, and they sit in their own eight-byte run at +760 - between the
# common-name pointer and the date of birth.
#
# HOW IT WAS FOUND (2026-09-10). A census of all 968 byte columns across 31,332
# players with attributes loaded: +760..+767 is the ONLY contiguous run of
# attribute-shaped columns left anywhere in the unclaimed part of the record,
# and no unclaimed column is on the 1..100 scale at all. There is no separate
# person object to chase - all three db::ACTUAL_PLAYER vtables (+0, +648, +688)
# sit inside the same 968-byte record, so the person data is inherited into it.
#
# WHICH COLUMN IS WHICH, from players rather than from guesswork:
#   +761  Callum McGregor and James Forrest are not the giveaway here; Mbappé,
#         Haaland, Bellingham and Kimmich all read 20, and it carries the
#         strongest correlation with CA of the eight (+0.38). Ambition.
#   +762  Callum McGregor 20 and James Forrest 20 - both one-club men - against
#         Enzo Fernández 2. Loyalty.
#   +764  Kane, Kimmich, Modrić and Ødegaard all 20. Professionalism.
#   +767  Vinícius Júnior 20, the highest in the save, and the only column with
#         a low-skewed distribution and genuine zeros. Controversy.
# The remaining four follow from the order: the first seven are alphabetical,
# and Controversy is appended at the end, which is what you would expect from
# an attribute added to the database years after the other seven.
#
# SCALE. These are stored 1..20, not 1..100 like the visible attributes. They
# are scaled x5 into `raw` so every consumer can work on one scale; there is no
# hidden precision there, those values are always exact multiples of five.
PERSON_ATTRIBUTES = [
    "Adaptability",      # p0, +760
    "Ambition",          # p1, +761
    "Loyalty",           # p2, +762
    "Pressure",          # p3, +763
    "Professionalism",   # p4, +764
    "Sportsmanship",     # p5, +765
    "Temperament",       # p6, +766
    "Controversy",       # p7, +767
]
assert len(PERSON_ATTRIBUTES) == LEN_PERSON

HIDDEN = {"Consistency", "Dirtiness", "ImportantMatches",
          "InjuryProneness", "Versatility"} | set(PERSON_ATTRIBUTES)
FEET = {"LeftFoot", "RightFoot"}


def to_displayed(raw: int) -> int:
    """Convert a stored 1..100 attribute to the 1..20 the UI shows."""
    return max(1, int(raw / 5 + 0.5))


def decode_dob(packed: int):
    """DOB is packed as (year << 16) | day_of_year. Verified on two players:
    2010<<16 | 346 = 12 Dec 2010, and 2010<<16 | 294 = 21 Oct 2010."""
    year, doy = packed >> 16, packed & 0xFFFF
    if not (1850 < year < 2200) or not (1 <= doy <= 366):
        return None
    try:
        return dt.date(year, 1, 1) + dt.timedelta(days=doy - 1)
    except ValueError:
        return None


def read_text(read, address):
    """Follow ONE pointer to a u32 length and UTF-8 text (db::NATION fields)."""
    a = int.from_bytes(read(address, 8) or b"", "little")
    if not (0x10000000000 < a < 0x7FF000000000):
        return None
    head = read(a, 4)
    if len(head) < 4:
        return None
    n = int.from_bytes(head, "little")
    if not (0 < n <= 60):
        return None
    raw = read(a + 4, n)
    try:
        return raw.decode("utf-8") if len(raw) == n else None
    except UnicodeDecodeError:
        return None


def read_club_display_name(read, club):
    """FM27 full and short display names, stored separately from the abbreviation."""
    return read_text(read, club + 0xc0) or read_text(read, club + 0xc8)


def read_name(read, address):
    """Follow a name pointer to its text. `read(addr, n) -> bytes`.

    The chain is player+728 -> obj -> [obj+0] -> record+12, where that address
    holds a u32 length followed by UTF-8 bytes. Note it points at record+12, not
    at the record start or at the text - which is why searching for pointers to
    either of those found nothing.
    """
    a = int.from_bytes(read(address, 8) or b"", "little") if True else 0
    if not (0x10000000000 < a < 0x7FF000000000):
        return None
    b = int.from_bytes(read(a, 8) or b"\0" * 8, "little")
    if not (0x10000000000 < b < 0x7FF000000000):
        return None
    head = read(b, 4)
    if len(head) < 4:
        return None
    n = int.from_bytes(head, "little")
    if not (0 < n <= 60):
        return None
    raw = read(b + 4, n)
    if len(raw) < n:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def decode_contract(data: bytes):
    """Parse a 200-byte db::FULL_CONTRACT. Returns (weekly_wage, expiry_date).

    Verified on five players: the stored wage is exact and Genie Scout rounds it
    for display (Smit reads 42,304 where the UI says 42,300).
    """
    if len(data) < CONTRACT_SIZE:
        return None, None
    wage = int.from_bytes(data[OFF_C_WAGE:OFF_C_WAGE + 4], "little")
    expiry = decode_dob(int.from_bytes(data[OFF_C_EXPIRY:OFF_C_EXPIRY + 4], "little"))
    return (wage if 0 < wage < 10_000_000 else None), expiry


@dataclass
class Player:
    address: int
    uid: int
    ca: int
    pa: int
    dob: "dt.date | None"
    height_cm: int
    reputation_home: int
    reputation_current: int
    reputation_world: int
    first_name: "str | None" = None
    last_name: "str | None" = None
    common_name: "str | None" = None
    team_addr: int = 0
    club: "str | None" = None
    comp_addr: int = 0
    value: int = 0
    wage: "int | None" = None
    contract_expiry: "dt.date | None" = None
    contract_addr: int = 0
    nation_addr: int = 0                             # -> db::NATION
    positions: dict = field(default_factory=dict)   # name -> 1..20
    raw: dict = field(default_factory=dict)         # name -> 1..100
    attributes: dict = field(default_factory=dict)  # name -> 1..20
    gender: "str | None" = None  # men / women; unknown is never assumed men
    contract_team_addr: int = 0
    person_shift: int = 0  # additional staff subobject before the shared person fields
    asking_price: "int | None" = None  # populated only from a verified club-set amount
    nationality_code: "str | None" = None  # primary db::NATION three-letter FM code
    playing_club_name: "str | None" = None

    @property
    def unattached(self):
        return not (self.team_addr or self.contract_addr or self.club)

    @property
    def club_label(self):
        return self.playing_club_name or self.club or ('Unattached' if self.unattached else None)

    def age(self, as_of: "dt.date | None" = None):
        """FM does not store age; it derives it from the DOB, so we do too.

        Pass the IN-GAME date, not today's - a save running in 2032 will give
        nonsense ages against the system clock. Locating the game clock in
        memory is still to do.
        """
        if not self.dob:
            return None
        t = as_of or dt.date.today()
        return t.year - self.dob.year - ((t.month, t.day) < (self.dob.month, self.dob.day))

    @property
    def name(self):
        """What FM would put on the shirt: the display name when there is one.

        Vinícius is 'Vinícius José' + 'Paixão de Oliveira Júnior' in full, but
        FM shows 'Vinícius Júnior'. Most players have no display name and fall
        back to first + surname.
        """
        return self.common_name or self.full_name

    @property
    def full_name(self):
        return " ".join(x for x in (self.first_name, self.last_name) if x) or None

    @property
    def natural_positions(self):
        return [p for p, v in self.positions.items() if v >= 20]

    def __repr__(self):
        return "<Player %s (%s) uid=%d CA=%d PA=%d %s>" % (
            self.name or "?", self.club or "-", self.uid, self.ca, self.pa,
            "/".join(self.natural_positions) or "-")


def parse_record(data: bytes, address: int = 0, gender_offset: int | None = None,
                 *, person_signature: bytes | None = None) -> Player:
    """Turn a 968-byte db::ACTUAL_PLAYER record into a Player."""
    if len(data) < RECORD_SIZE:
        raise ValueError("need %d bytes, got %d" % (RECORD_SIZE, len(data)))
    # A copy of the primary vtable pointer can also appear outside a player.
    if person_signature is not None and not data.startswith(person_signature, 648):
        raise ValueError("Missing ACTUAL_PLAYER person subobject.")

    def u16(o):
        return int.from_bytes(data[o:o + 2], "little")

    def u32(o):
        return int.from_bytes(data[o:o + 4], "little")

    def u64(o):
        return int.from_bytes(data[o:o + 8], "little")

    pos = data[OFF_POSITIONS:OFF_POSITIONS + LEN_POSITIONS]
    att = data[OFF_ATTRIBUTES:OFF_ATTRIBUTES + LEN_ATTRIBUTES]
    per = data[OFF_PERSON:OFF_PERSON + LEN_PERSON]
    raw = dict(zip(ATTRIBUTES, att))
    shown = {n: to_displayed(v) for n, v in zip(ATTRIBUTES, att)}
    for n, v in zip(PERSON_ATTRIBUTES, per):
        shown[n] = v          # already 1..20
        raw[n] = v * 5        # put on the same 1..100 scale as everything else
    return Player(
        address=address,
        gender=("women" if data[gender_offset] & 0x10 else "men")
               if gender_offset is not None else None,
        uid=u32(OFF_UID),
        ca=u16(OFF_CA),
        pa=u16(OFF_PA),
        dob=decode_dob(u32(OFF_DOB)),
        height_cm=u16(OFF_HEIGHT_CM),
        reputation_home=u16(OFF_REP_HOME),
        reputation_current=u16(OFF_REP_CURRENT),
        reputation_world=u16(OFF_REP_WORLD),
        value=u32(OFF_VALUE),
        team_addr=u64(OFF_TEAM_PTR),
        contract_addr=u64(OFF_CONTRACT_PTR),
        nation_addr=u64(OFF_NATION),
        positions=dict(zip(POSITIONS, pos)),
        raw=raw,
        attributes=shown,
    )
