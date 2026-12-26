"""One-off generator for sample + fixture data. Output files are the committed artifacts."""
import csv
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"
FIX = REPO / "tests" / "fixtures"
DATA.mkdir(exist_ok=True)
FIX.mkdir(parents=True, exist_ok=True)

# canonical full name -> FM short code (inverse of config/column_map.json attributes)
SHORT = {
    "Corners": "Cor", "Crossing": "Cro", "Dribbling": "Dri", "Finishing": "Fin",
    "First Touch": "Fir", "Free Kick Taking": "Fre", "Heading": "Hea", "Long Shots": "Lon",
    "Long Throws": "L Th", "Marking": "Mar", "Passing": "Pas", "Penalty Taking": "Pen",
    "Tackling": "Tck", "Technique": "Tec", "Aggression": "Agg", "Anticipation": "Ant",
    "Bravery": "Bra", "Composure": "Cmp", "Concentration": "Cnt", "Decisions": "Dec",
    "Determination": "Det", "Flair": "Fla", "Leadership": "Ldr", "Off the Ball": "OtB",
    "Positioning": "Pos", "Teamwork": "Tea", "Vision": "Vis", "Work Rate": "Wor",
    "Acceleration": "Acc", "Agility": "Agi", "Balance": "Bal", "Jumping Reach": "Jum",
    "Natural Fitness": "Nat", "Pace": "Pac", "Stamina": "Sta", "Strength": "Str",
    "Aerial Reach": "Aer", "Command of Area": "Cmd", "Communication": "Com",
    "Eccentricity": "Ecc", "Handling": "Han", "Kicking": "Kic", "One on Ones": "1v1",
    "Punching": "Pun", "Reflexes": "Ref", "Rushing Out": "TRO", "Throwing": "Thr",
}
ns = json.loads((REPO / "config" / "attributes.json").read_text())
TECH, MENT, PHYS, GK = ns["technical"], ns["mental"], ns["physical"], ns["goalkeeping"]
OUTFIELD = TECH + MENT + PHYS
GK_SET = GK + MENT + PHYS
ALL_ATTRS = TECH + MENT + PHYS + GK  # 47 columns, FM-export-like


def outfield(base=10, **over):
    d = {a: base for a in OUTFIELD}
    d.update(over)
    return d


def gk(base=10, **over):
    d = {a: base for a in GK_SET}
    d.update(over)
    return d


# --- archetypes --------------------------------------------------------------
CB = outfield(Marking=16, Tackling=15, Positioning=15, Anticipation=15, Heading=14,
              **{"Jumping Reach": 14}, Composure=15, Strength=14, Pace=15, Passing=13,
              Decisions=14, Concentration=14, Bravery=14, Determination=15,
              **{"Work Rate": 13}, Stamina=13, Acceleration=14, Agility=12, Balance=13,
              Aggression=12, Teamwork=14, Leadership=13)
STRIKER = outfield(Finishing=17, **{"Off the Ball": 16, "First Touch": 15}, Composure=15,
                   Dribbling=16, Pace=17, Acceleration=17, Anticipation=14, Technique=15,
                   Agility=15, Balance=14, Flair=15, Heading=13, Strength=13,
                   Determination=14, **{"Work Rate": 11}, Finishing_=0)
STRIKER.pop("Finishing_", None)
PLAYMAKER = outfield(Passing=17, Vision=17, Decisions=16, Composure=16,
                     **{"Work Rate": 14, "First Touch": 16, "Off the Ball": 14}, Stamina=14,
                     Teamwork=16, Technique=16, Anticipation=15, Agility=13, Balance=14,
                     Flair=13, Dribbling=13)
KEEPER = gk(Reflexes=17, Handling=16, **{"One on Ones": 15, "Command of Area": 14,
            "Aerial Reach": 15}, Positioning=16, Kicking=13, Communication=13,
            Concentration=15, Anticipation=14, Decisions=14, Bravery=14, Agility=15,
            **{"Jumping Reach": 15}, Strength=13)


def nudge(d, **delta):
    out = dict(d)
    for k, v in delta.items():
        out[k] = max(1, min(20, out[k] + v))
    return out


# --- legends (sample) --------------------------------------------------------
def legend(lid, name, group, age, era, attrs):
    return {"id": lid, "name": name, "position_group": group,
            "snapshot_age": age, "era": era, "attributes": attrs}


sample_legends = [
    legend("maldini_paolo", "Paolo Maldini", "DC", 18, "SAMPLE DATA - illustrative only", CB),
    legend("nesta_alessandro", "Alessandro Nesta", "DC", 18, "SAMPLE DATA - illustrative only",
           nudge(CB, Pace=1, Marking=-1, Composure=1)),
    legend("ronaldo_r9", "Ronaldo (R9)", "ST", 17, "SAMPLE DATA - illustrative only", STRIKER),
    legend("henry_thierry", "Thierry Henry", "ST", 18, "SAMPLE DATA - illustrative only",
           nudge(STRIKER, Pace=1, Finishing=-1, Composure=1)),
    legend("xavi_hernandez", "Xavi Hernandez", "MC", 18, "SAMPLE DATA - illustrative only", PLAYMAKER),
    legend("buffon_gigi", "Gianluigi Buffon", "GK", 18, "SAMPLE DATA - illustrative only", KEEPER),
]
for reference in sample_legends:
    reference["reference_kind"] = "illustrative"
    reference["tier"] = "world_class" if reference["id"] in {"nesta_alessandro", "henry_thierry"} else "all_time"
(DATA / "legends.sample.json").write_text(json.dumps(sample_legends, indent=2) + "\n", encoding="utf-8")


# --- players (sample) --------------------------------------------------------
# (name, age, position, attribute-dict-or-None-for-blank-cells)
def with_dirty(d, ranges=None, blanks=None):
    """Return a row dict (full name -> str cell), injecting ranges/blanks."""
    row = {a: str(d[a]) for a in d}
    for a, txt in (ranges or {}).items():
        row[a] = txt
    for a in (blanks or []):
        row[a] = ""
    return row


sample_players = [
    ("Marco Bianchi", 18, "D (C)", with_dirty(nudge(CB, Pace=-1, Passing=1))),
    ("Junior Santos", 19, "ST (C)", with_dirty(nudge(STRIKER, Dribbling=-1),
                                               ranges={"Finishing": "15-18"}, blanks=["Corners"])),
    ("Liam Carter", 17, "M (C)", with_dirty(nudge(PLAYMAKER, Stamina=1))),
    ("Keeper Kid", 18, "GK", with_dirty(nudge(KEEPER, Kicking=1))),
    ("Old Veteran", 27, "D (C)", with_dirty(CB)),          # filtered out by max_age
    ("Mystery Kid", 18, "Libero", with_dirty(nudge(CB, Heading=-1))),  # unmapped position
]


def write_players_csv(path, players, header_codes):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Name", "Age", "Position"] + [SHORT[a] for a in header_codes])
        for name, age, pos, row in players:
            w.writerow([name, age, pos] + [row.get(a, "") for a in header_codes])


# Full FM-like export: all 47 attribute columns, short-code headers.
write_players_csv(DATA / "players.sample.csv", sample_players, ALL_ATTRS)


def write_players_html(path, players, header_attrs, use_full_names=True):
    head = header_attrs if use_full_names else [SHORT[a] for a in header_attrs]
    rows_html = []
    th = "".join(f"<th>{h}</th>" for h in (["Name", "Age", "Position"] + list(head)))
    rows_html.append(f"<tr>{th}</tr>")
    for name, age, pos, row in players:
        tds = [name, str(age), pos] + [row.get(a, "") for a in header_attrs]
        rows_html.append("<tr>" + "".join(f"<td>{c}</td>" for c in tds) + "</tr>")
    html = (
        "<html><head><meta charset='utf-8'><title>FM Export</title></head><body>\n"
        "<table border='1'>\n" + "\n".join(rows_html) + "\n</table>\n</body></html>\n"
    )
    Path(path).write_text(html, encoding="utf-8")


# HTML export uses full attribute names (exercises identity mapping) for two players.
write_players_html(DATA / "players.sample.html", sample_players[:3], OUTFIELD, use_full_names=True)


# --- known-case fixtures (deterministic, obvious separation) -----------------
DEF = outfield(Marking=18, Tackling=18, Positioning=17, Heading=16, Strength=15,
               Finishing=4, Dribbling=5, Pace=12)
ATT = outfield(Finishing=18, Dribbling=17, **{"Off the Ball": 17}, Pace=17, Acceleration=17,
               Marking=4, Tackling=4)
known_legends = [
    legend("defender_ideal", "Ideal Defender", "DC", 18, "fixture", DEF),
    legend("striker_ideal", "Ideal Striker", "ST", 18, "fixture", ATT),
]
(FIX / "legends.known.json").write_text(json.dumps(known_legends, indent=2) + "\n", encoding="utf-8")

known_players = [
    ("Clear Defender", 18, "D (C)", with_dirty(nudge(DEF, Tackling=-1))),
    ("Clear Striker", 18, "ST (C)", with_dirty(nudge(ATT, Finishing=-1))),
]
write_players_csv(FIX / "players.known.csv", known_players, ALL_ATTRS)
write_players_html(FIX / "players.known.html", known_players, OUTFIELD, use_full_names=True)

# column_map.alt.json: renamed headers (for the renamed-column error test)
alt = {
    "_comment": "fixture: deliberately renamed headers; only maps a couple columns",
    "meta": {"Player Name": "Name", "Years": "Age", "Pos": "Position"},
    "attributes": {"Tackling": "Tackling", "Marking": "Marking"},
}
(FIX / "column_map.alt.json").write_text(json.dumps(alt, indent=2) + "\n", encoding="utf-8")

print("wrote sample + fixture data")
print("sample players:", [p[0] for p in sample_players])
print("sample legends:", [l["id"] for l in sample_legends])

