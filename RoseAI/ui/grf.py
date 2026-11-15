"""Read and write Genie Scout 26 rating-coefficient files (.grf, and rating.dat).

Decoded 10 September 2026 from FMGenieScout.exe itself, not by guessing:

- the record layout is the order of the spin-edits in the save routine
  (TfrmPlayerRatingEdit, VA 0xaede86), which reads each control and writes
  one byte for it
- the ranges come from the form resource (TPF0 TfrmPlayerRatingEdit):
  every coefficient is 0..100 except the five "lower is better" attributes,
  which are -100..0, and Weight, which is 0..120
- the header is read and checked at VA 0xae85b4: the 4-byte magic 'ntr.',
  a u16 version (2), then two Delphi TDateTime doubles, created and modified

File layout, 726 bytes:

    0   4  b'ntr.'
    4   2  u16 version = 2
    6   8  f64 created   (days since 1899-12-30)
   14   8  f64 modified
   22 704  11 records x 64 signed bytes, in POSITIONS order

A caveat from GeorgeFloydOverdosed's Premier League 2.1 post on FM-Arena:
Genie Scout "cannot utilize weightings for hidden attributes correctly". The
numbers are stored faithfully; what GS then does with the negative ones is its
business. Rose-bot now reads weights/ratings.grf through ratings.py (October 2026).
The legacy agent/gen/mkweights.py exporter still writes the old PL2.1 profile.

Stdlib only.
"""

import datetime as _dt
import struct

MAGIC = b"ntr."
VERSION = 2
HEADER = 22
RECORD = 64

# The 11 Genie Scout positions, in file order.
POSITIONS = ["GK", "Sweeper", "CentreBack", "FullBack", "DefensiveMidfielder",
             "WingBack", "Midfielder", "AttackingMidfielder", "Winger",
             "FastStriker", "TargetStriker"]

# The 64 bytes of one record. Names on the right are rose_scanner.fm26 keys
# (ATTRIBUTES + PERSON_ATTRIBUTES) so a record maps straight onto player.raw.
# Two bytes are not attributes: Weight (0..120, a per-position multiplier)
# and CurrentAbility (a hidden control in the editor, 0..100).
SLOTS = [
    "Weight", "CurrentAbility",
    # Technical Attributes
    "Corners", "Crossing", "Dribbling", "Finishing", "FirstTouch", "FreeKicks",
    "Heading", "LongShots", "LongThrows", "Marking", "Passing",
    "PenaltyTaking", "Tackling", "Technique",
    # Feet
    "LeftFoot", "RightFoot",
    # Mental Attributes (GS keeps FM's internal names: Creativity = Vision,
    # Influence = Leadership, which is why they sort where they do)
    "Aggression", "Anticipation", "Bravery", "Composure", "Concentration",
    "Consistency", "Vision", "Decisions", "Determination", "Dirtiness",
    "Flair", "ImportantMatches", "Leadership", "OffTheBall", "Positioning",
    "Teamwork", "WorkRate",
    # Physical Attributes
    "Acceleration", "Agility", "Balance", "InjuryProneness", "JumpingReach",
    "NaturalFitness", "Pace", "Stamina", "Strength", "Versatility",
    # Goalkeeping Attributes
    "AerialReach", "CommandOfArea", "Communication", "Eccentricity",
    "Handling", "Kicking", "OneOnOnes", "Reflexes", "RushingOut",
    "TendencyToPunch", "Throwing",
    # Mental Traits
    "Adaptability", "Ambition", "Controversy", "Loyalty", "Pressure",
    "Professionalism", "Sportsmanship", "Temperament",
]
assert len(SLOTS) == RECORD

# Genie Scout only accepts these as zero or negative (spin-edit -100..0).
NEGATIVE_ONLY = {"Dirtiness", "InjuryProneness", "Controversy",
                 "Eccentricity", "TendencyToPunch"}

# Which Genie Scout position record an FM position code corresponds to.
# Wide midfielders and wide attacking midfielders share the Winger record;
# ST reads FastStriker (TargetStriker is conventionally a set-piece variant).
FROM_FM = {
    "GK": "GK", "DC": "CentreBack", "DR": "FullBack", "DL": "FullBack",
    "WBR": "WingBack", "WBL": "WingBack", "DM": "DefensiveMidfielder",
    "MC": "Midfielder", "MR": "Winger", "ML": "Winger",
    "AMC": "AttackingMidfielder", "AMR": "Winger", "AML": "Winger",
    "ST": "FastStriker",
}

_EPOCH = _dt.datetime(1899, 12, 30)


def _to_tdatetime(when):
    return (when - _EPOCH).total_seconds() / 86400.0


def _from_tdatetime(days):
    return _EPOCH + _dt.timedelta(days=days)


def _clamp(name, v):
    v = int(round(v))
    if name == "Weight":
        return max(0, min(120, v))
    if name in NEGATIVE_ONLY:
        return max(-100, min(0, v))
    return max(0, min(100, v))


def read(path_or_bytes):
    """Return {"version", "created", "modified", "ratings"}.

    ratings is {gs_position: {slot_name: int}} with every one of the 64 slots.
    """
    data = path_or_bytes
    if not isinstance(data, (bytes, bytearray)):
        with open(path_or_bytes, "rb") as f:
            data = f.read()
    if data[:4] != MAGIC:
        raise ValueError("not a Genie Scout rating file (magic %r)" % data[:4])
    version = struct.unpack_from("<H", data, 4)[0]
    if version != VERSION:
        raise ValueError("unsupported rating file version %d" % version)
    need = HEADER + RECORD * len(POSITIONS)
    if len(data) != need:
        raise ValueError("expected %d bytes, got %d" % (need, len(data)))
    created, modified = struct.unpack_from("<dd", data, 6)
    ratings = {}
    for i, pos in enumerate(POSITIONS):
        rec = struct.unpack_from("<64b", data, HEADER + RECORD * i)
        ratings[pos] = dict(zip(SLOTS, rec))
    return {"version": version, "created": _from_tdatetime(created),
            "modified": _from_tdatetime(modified), "ratings": ratings}


def write(path, ratings, created=None, modified=None):
    """Write ratings ({gs_position: {slot: value}}) as a .grf Genie Scout loads.

    Missing positions or slots are written as 0 (Weight defaults to 100).
    Values are clamped to the ranges Genie Scout's editor enforces, so a
    positive injury-proneness weight is written as 0, as GS itself would.
    Returns the bytes written.
    """
    now = _dt.datetime.now()
    out = bytearray(MAGIC)
    out += struct.pack("<H", VERSION)
    out += struct.pack("<dd", _to_tdatetime(created or now),
                       _to_tdatetime(modified or now))
    for pos in POSITIONS:
        rec = ratings.get(pos, {})
        row = []
        for name in SLOTS:
            default = 100 if name == "Weight" else 0
            row.append(_clamp(name, rec.get(name, default)))
        out += struct.pack("<64b", *row)
    if path:
        with open(path, "wb") as f:
            f.write(out)
    return bytes(out)


def weights_for(ratings, fm_position):
    """The non-zero attribute coefficients a file gives an FM position code.

    Weight and CurrentAbility are left out: they are not attributes.
    Negative values are kept negative - they mean lower is better.
    """
    rec = ratings[FROM_FM[fm_position]]
    return {k: v for k, v in rec.items()
            if v and k not in ("Weight", "CurrentAbility")}


if __name__ == "__main__":
    import sys
    f = read(sys.argv[1])
    print("version %d  created %s  modified %s" % (
        f["version"], f["created"].date(), f["modified"].date()))
    width = max(len(s) for s in SLOTS)
    short = ["GK", "SW", "DC", "FB", "DM", "WB", "MC", "AM", "W", "FS", "TS"]
    print(" " * width + "".join("%5s" % s for s in short))
    for s in SLOTS:
        print(s.ljust(width) + "".join(
            "%5d" % f["ratings"][p][s] for p in POSITIONS))
