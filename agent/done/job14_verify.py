"""Job 14 - end-to-end verification: live memory -> named attributes."""

import datetime as dt
import os
import sys

import memkit as mk

sys.path.insert(0, os.path.join(os.path.dirname(mk.RESULTS), "..", "RoseAI", "src", "rose_scanner"))
sys.path.insert(0, r"C:\projects\rosebot\RoseAI\src\rose_scanner")
import fm26

VT = 0x7FFEB34D9828
WANT = {2002131583: "Alex Mills", 2002133839: "Wouter Smit"}
GAME_DATE = dt.date(2032, 6, 1)      # approximate; save is in the 2031-32 season

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    needle = VT.to_bytes(8, "little")
    addrs = []
    for r in p.regions(types=(mk.MEM_PRIVATE,), writable_only=True):
        off = 0
        while off < r["size"]:
            n = min(64 << 20, r["size"] - off)
            d = p.read(r["base"] + off, n)
            if len(d) < n:
                d = p.read_safe(r["base"] + off, n)
            for i in mk.find_needle(d, needle, align=8):
                addrs.append(r["base"] + off + i)
            off += n
    print("live records: %d\n" % len(addrs))

    players = []
    for a in sorted(addrs):
        raw = p.read_safe(a, fm26.RECORD_SIZE)
        if len(raw) != fm26.RECORD_SIZE:
            continue
        pl = fm26.parse_record(raw, a)
        players.append(pl)

    for pl in players:
        if pl.uid not in WANT:
            continue
        print("=" * 70)
        print("%s   uid %d @ 0x%x" % (WANT[pl.uid], pl.uid, pl.address))
        print("=" * 70)
        print("CA %d   PA %d   DOB %s   age %s   height %dcm"
              % (pl.ca, pl.pa, pl.dob, pl.age(GAME_DATE), pl.height_cm))
        print("reputation  home %d  current %d  world %d"
              % (pl.reputation_home, pl.reputation_current, pl.reputation_world))
        print("positions   %s"
              % ", ".join("%s %d" % (k, v) for k, v in pl.positions.items() if v > 1))
        groups = [
            ("Technical", ["Corners", "Crossing", "Dribbling", "Finishing", "FirstTouch",
                           "FreeKicks", "Heading", "LongShots", "LongThrows", "Marking",
                           "Passing", "PenaltyTaking", "Tackling", "Technique"]),
            ("Mental", ["Anticipation", "Bravery", "Composure", "Concentration", "Decisions",
                        "Determination", "Flair", "Leadership", "OffTheBall", "Positioning",
                        "Vision", "WorkRate"]),
            ("Physical", ["Acceleration", "Agility", "Balance", "JumpingReach",
                          "NaturalFitness", "Pace", "Stamina", "Strength"]),
            ("Hidden", ["Consistency", "Dirtiness", "ImportantMatches",
                        "InjuryProneness", "Versatility"]),
            ("Feet", ["LeftFoot", "RightFoot"]),
        ]
        for name, keys in groups:
            print("\n  %s" % name)
            for k in keys:
                print("    %-18s %2d   (raw %3d = %.1f)"
                      % (k, pl.attributes[k], pl.raw[k], pl.raw[k] / 5.0))
        amb = [k for k in fm26.ATTRIBUTES if k.endswith("?")]
        print("\n  Unresolved columns: %s"
              % ", ".join("%s=%d" % (k, pl.attributes[k]) for k in amb))
        print()

    # sanity: population overview
    best = sorted(players, key=lambda x: -x.ca)[:10]
    print("=" * 70)
    print("top 10 players in the save by Current Ability")
    print("=" * 70)
    for pl in best:
        print("  uid %-12d CA %3d PA %3d  %-12s dob %s"
              % (pl.uid, pl.ca, pl.pa,
                 "/".join(pl.natural_positions) or "-", pl.dob))
