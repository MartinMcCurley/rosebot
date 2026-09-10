"""Match-engine attribute weights for FM26 26.3.

GENERATED - do not hand-edit. Rebuild with agent/gen/mkweights.py, which
reads C:/projects/fm/FM26-attribute-weights.html and applies the Knap floor
below. Edit the HTML or this generator, not the output.

These weights answer a different question from the old engine.ROLES dicts.
Those asked what a good footballer looks like. These ask what the FM26 match
engine actually rewards, which is not the same thing and in places is the
opposite of it. Crossing, Decisions, Marking, Positioning, Off The Ball,
Teamwork, Bravery and Leadership all measure at or below the noise floor and
are weighted zero here; Crossing is worse than useless because its response
is non-monotonic, so weighting it actively mis-ranks wingers.

Scale: 0-100 per column, normalised so each position's top attribute is 100.
Sources are FM-Arena's FM24 attribute test (~9,000 matches per attribute)
re-scaled by the FM26 tier changes, the 26.1.3 engine notes, and
harvestgreen22's 2026 goalkeeper re-test for the GK column.

KNAP FLOOR. Where Knap's FM26 key-attribute list names an attribute for a
position and the measured table gives it less than 10, it is lifted to 10.
Two independent sources agreeing is worth a small weight; it is never
allowed to override a measured number that is already higher. Everything
Knap does not name keeps its measured value, including the zeros.
Lifted by the floor:
    MC   Vision             0 -> 10
    AMC  Vision             0 -> 10
    GK   ImportantMatches   6 -> 10
    GK   OneOnOnes          5 -> 10
    GK   Concentration      2 -> 10
    GK   Anticipation       2 -> 10
"""

# Attribute names are the keys used by rose_scanner.fm26.ATTRIBUTES.
# Pressure lives at record +763 and only became readable in September 2026;
# it is the single highest-value hidden attribute in the table.

POSITION_WEIGHTS = {
    "DR"   : {
        "Pace": 100, "Acceleration": 96, "JumpingReach": 37, "WorkRate": 34,
        "Pressure": 33, "Agility": 31, "Dribbling": 22, "Stamina": 20,
        "Anticipation": 19, "Concentration": 19, "Consistency": 16,
        "Balance": 14, "Determination": 12, "Strength": 12,
        "ImportantMatches": 10, "FirstTouch": 7, "LongShots": 7,
        "Finishing": 6, "Passing": 6, "Composure": 5, "Heading": 5,
        "NaturalFitness": 4, "Tackling": 3, "Technique": 3, "Corners": 1,
        "FreeKicks": 1,
    },
    "DC"   : {
        "Pace": 100, "Acceleration": 93, "JumpingReach": 48, "WorkRate": 35,
        "Pressure": 32, "Agility": 31, "Concentration": 19,
        "Anticipation": 18, "Stamina": 17, "Consistency": 16, "Dribbling": 14,
        "Strength": 14, "Balance": 13, "Determination": 12,
        "ImportantMatches": 10, "FirstTouch": 6, "Heading": 6, "LongShots": 4,
        "NaturalFitness": 4, "Passing": 4, "Composure": 3, "Finishing": 3,
        "Tackling": 3, "Technique": 2,
    },
    "DL"   : {
        "Pace": 100, "Acceleration": 96, "JumpingReach": 37, "WorkRate": 34,
        "Pressure": 33, "Agility": 31, "Dribbling": 22, "Stamina": 20,
        "Anticipation": 19, "Concentration": 19, "Consistency": 16,
        "Balance": 14, "Determination": 12, "Strength": 12,
        "ImportantMatches": 10, "FirstTouch": 7, "LongShots": 7,
        "Finishing": 6, "Passing": 6, "Composure": 5, "Heading": 5,
        "NaturalFitness": 4, "Tackling": 3, "Technique": 3, "Corners": 1,
        "FreeKicks": 1,
    },
    "WBR"  : {
        "Acceleration": 100, "Pace": 100, "WorkRate": 38, "JumpingReach": 37,
        "Agility": 33, "Pressure": 33, "Dribbling": 30, "Anticipation": 21,
        "Stamina": 21, "Concentration": 18, "Consistency": 17, "Balance": 15,
        "Strength": 13, "Determination": 12, "LongShots": 12, "Finishing": 11,
        "ImportantMatches": 11, "Passing": 10, "Composure": 8,
        "FirstTouch": 7, "Heading": 7, "Technique": 5, "NaturalFitness": 4,
        "Tackling": 2, "Corners": 1, "FreeKicks": 1,
    },
    "WBL"  : {
        "Acceleration": 100, "Pace": 100, "WorkRate": 38, "JumpingReach": 37,
        "Agility": 33, "Pressure": 33, "Dribbling": 30, "Anticipation": 21,
        "Stamina": 21, "Concentration": 18, "Consistency": 17, "Balance": 15,
        "Strength": 13, "Determination": 12, "LongShots": 12, "Finishing": 11,
        "ImportantMatches": 11, "Passing": 10, "Composure": 8,
        "FirstTouch": 7, "Heading": 7, "Technique": 5, "NaturalFitness": 4,
        "Tackling": 2, "Corners": 1, "FreeKicks": 1,
    },
    "DM"   : {
        "Pace": 100, "Acceleration": 97, "JumpingReach": 41, "WorkRate": 39,
        "Pressure": 33, "Agility": 32, "Dribbling": 24, "Anticipation": 20,
        "Concentration": 19, "Consistency": 17, "Stamina": 16, "Balance": 14,
        "Determination": 12, "Strength": 12, "LongShots": 11,
        "ImportantMatches": 10, "Finishing": 9, "FirstTouch": 7, "Passing": 7,
        "Composure": 6, "Heading": 6, "NaturalFitness": 4, "Technique": 4,
        "Tackling": 2, "Corners": 1, "FreeKicks": 1,
    },
    "MR"   : {
        "Acceleration": 100, "Pace": 96, "JumpingReach": 39, "Dribbling": 37,
        "Agility": 33, "Pressure": 33, "WorkRate": 31, "LongShots": 28,
        "Finishing": 25, "Anticipation": 22, "Consistency": 17, "Stamina": 17,
        "Concentration": 16, "Balance": 15, "Passing": 13, "Strength": 13,
        "Determination": 11, "ImportantMatches": 11, "Composure": 10,
        "Heading": 8, "FirstTouch": 7, "Technique": 6, "NaturalFitness": 4,
        "Corners": 1, "FreeKicks": 1, "Tackling": 1,
    },
    "MC"   : {
        "Acceleration": 100, "Pace": 98, "JumpingReach": 38, "WorkRate": 35,
        "Agility": 33, "Pressure": 33, "Dribbling": 32, "LongShots": 25,
        "Finishing": 23, "Anticipation": 21, "Concentration": 17,
        "Consistency": 17, "Balance": 15, "Stamina": 15, "Strength": 13,
        "Determination": 12, "ImportantMatches": 11, "Passing": 11,
        "Vision": 10, "Composure": 9, "FirstTouch": 7, "Heading": 7,
        "Technique": 5, "NaturalFitness": 4, "Tackling": 2, "Corners": 1,
        "FreeKicks": 1,
    },
    "ML"   : {
        "Acceleration": 100, "Pace": 96, "JumpingReach": 39, "Dribbling": 37,
        "Agility": 33, "Pressure": 33, "WorkRate": 31, "LongShots": 28,
        "Finishing": 25, "Anticipation": 22, "Consistency": 17, "Stamina": 17,
        "Concentration": 16, "Balance": 15, "Passing": 13, "Strength": 13,
        "Determination": 11, "ImportantMatches": 11, "Composure": 10,
        "Heading": 8, "FirstTouch": 7, "Technique": 6, "NaturalFitness": 4,
        "Corners": 1, "FreeKicks": 1, "Tackling": 1,
    },
    "AMR"  : {
        "Acceleration": 100, "Pace": 92, "Dribbling": 43, "LongShots": 37,
        "Agility": 36, "JumpingReach": 33, "Finishing": 32, "Pressure": 32,
        "WorkRate": 28, "Anticipation": 23, "Consistency": 17, "Balance": 16,
        "Passing": 16, "Concentration": 15, "Strength": 14, "Composure": 13,
        "Stamina": 13, "Determination": 11, "ImportantMatches": 10,
        "Heading": 9, "Technique": 8, "FirstTouch": 7, "NaturalFitness": 4,
        "Corners": 2, "FreeKicks": 2, "Tackling": 1,
    },
    "AMC"  : {
        "Acceleration": 100, "Pace": 92, "Dribbling": 43, "LongShots": 40,
        "Finishing": 34, "Agility": 32, "Pressure": 32, "JumpingReach": 31,
        "WorkRate": 28, "Anticipation": 23, "Consistency": 17, "Balance": 16,
        "Passing": 16, "Concentration": 15, "Strength": 14, "Composure": 13,
        "Stamina": 13, "Determination": 11, "ImportantMatches": 10,
        "Vision": 10, "Heading": 9, "Technique": 8, "FirstTouch": 7,
        "NaturalFitness": 4, "Corners": 2, "FreeKicks": 2, "Tackling": 1,
    },
    "AML"  : {
        "Acceleration": 100, "Pace": 92, "Dribbling": 43, "LongShots": 37,
        "Agility": 36, "JumpingReach": 33, "Finishing": 32, "Pressure": 32,
        "WorkRate": 28, "Anticipation": 23, "Consistency": 17, "Balance": 16,
        "Passing": 16, "Concentration": 15, "Strength": 14, "Composure": 13,
        "Stamina": 13, "Determination": 11, "ImportantMatches": 10,
        "Heading": 9, "Technique": 8, "FirstTouch": 7, "NaturalFitness": 4,
        "Corners": 2, "FreeKicks": 2, "Tackling": 1,
    },
    "ST"   : {
        "Acceleration": 100, "Pace": 91, "JumpingReach": 51, "Dribbling": 45,
        "Finishing": 41, "Agility": 32, "Pressure": 32, "LongShots": 31,
        "WorkRate": 28, "Anticipation": 23, "Consistency": 17, "Passing": 17,
        "Balance": 16, "Concentration": 14, "Strength": 14, "Composure": 13,
        "Stamina": 13, "Heading": 12, "Determination": 11,
        "ImportantMatches": 10, "Technique": 8, "FirstTouch": 7,
        "NaturalFitness": 4, "Corners": 2, "FreeKicks": 2, "Tackling": 1,
    },
}

GK_WEIGHTS = {
    "Reflexes": 100, "Agility": 62, "Acceleration": 37, "Pressure": 32,
    "AerialReach": 27, "Pace": 27, "Anticipation": 10, "Concentration": 10,
    "ImportantMatches": 10, "OneOnOnes": 10, "Consistency": 6, "Composure": 3,
    "Determination": 3, "JumpingReach": 3, "Balance": 2, "CommandOfArea": 2,
    "Communication": 2, "Handling": 2, "Positioning": 2, "Strength": 2,
    "Bravery": 1, "Kicking": 1, "RushingOut": 1,
}


# Filters, not weights. These move results more than most attributes but do not
# belong in a weighted mean - a player either clears them or he is not a target.
#
#   Pressure          the largest hidden-attribute effect measured, 27.1% win
#                     rate across its range, and sharply non-linear: two thirds
#                     of the damage happens between 1 and 6. A threshold, not a
#                     gradient, so filter rather than weight it.
#   InjuryProneness   a 15/15 player with proneness 1 performs like a 20/20
#                     player with proneness 20.
#   Professionalism   Knap lists it as a key attribute; the measured table
#                     treats it as a development gate. Both agree it is a floor.
#   Determination     same - a gate on growth, not on match day.
#   NaturalFitness    squad-wide floor; aim for a third of the squad at 14+.
#
# Values are on the 1-20 displayed scale.
FILTERS = {
    "Pressure": (8, None),
    "InjuryProneness": (None, 10),
    "Professionalism": (8, None),
    "Determination": (6, None),
    "NaturalFitness": (7, None),
}

# Set-piece-heavy or big-man-up-top variant of the ST column. Jumping Reach was
# worth +14 goals a season in testing, most of it from set pieces. Acceleration
# and Pace stay at 100 regardless - a slow target man still loses.
TARGET_FORWARD = {"JumpingReach": 85, "Heading": 30, "Strength": 25}


def weights_for(position, target_man=False):
    """Weights for an FM position code (GK, DR, DC, ... ST)."""
    if position == "GK":
        return dict(GK_WEIGHTS)
    w = dict(POSITION_WEIGHTS[position])
    if target_man and position == "ST":
        w.update(TARGET_FORWARD)
    return w
