"""Generate the cross-language golden fixtures for the C# engine port (ROADMAP M9).

This does NOT run ``evaluate_all`` over the happy-path sample squad and call it a day --
a golden regression only proves the branches it exercises. Instead it emits a deliberate
*branch matrix*: every ``PlayerEvaluation.note``, both metrics x all three calibrations,
n<=2 (thin) pools, a sub-70% known-weight breach plus a just-above-floor partial, the age
min/max/over/under boundaries, the multi-player squad percentile vs the single-player
(None) case, and the weighted-cosine zero/degenerate-norm guard.

Seeded from the Phase-1 ``tests/fixtures/*.known.*`` data where possible, with a handful
of synthetic scenarios for branches the happy path cannot reach.

Outputs (deterministic; committed; re-running produces no git diff):
  tests/fixtures/engine_cases.json     -- prepared INPUTS (scoring, players, legends) +
                                          per-group weight vectors as ordered [attr, w] pairs
  tests/fixtures/engine_expected.json  -- the Python engine's OUTPUTS for those inputs

The C# port reads engine_cases.json, runs the ported engine, and must reproduce
engine_expected.json exactly (ints/strings exact, floats within 1e-9).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from next_mod.config import Config, ScoringConfig
from next_mod.engine import evaluate_all
from next_mod.loaders import load_legends, load_players
from next_mod.models import Legend, Player

REPO = Path(__file__).resolve().parents[1]
CONFIG_DIR = REPO / "config"
FIXTURES = REPO / "tests" / "fixtures"

CONFIG = Config.from_dir(CONFIG_DIR)
OUTFIELD = CONFIG.namespace.outfield  # canonical order: technical + mental + physical


# -- input builders -----------------------------------------------------------

def player(name, age, position_raw, groups, attrs=None, *, full=True, base=10.0) -> Player:
    a: dict[str, float | None] = {}
    if full:
        a = {k: float(base) for k in OUTFIELD}
    for k, v in (attrs or {}).items():
        a[k] = None if v is None else float(v)
    return Player(name=name, age=age, position_raw=position_raw, groups=list(groups), attributes=a)


def legend(lid, name, group, snap_age, attrs=None, *, base=10.0) -> Legend:
    a = {k: float(base) for k in OUTFIELD}
    for k, v in (attrs or {}).items():
        a[k] = float(v)
    return Legend(id=lid, name=name, position_group=group, snapshot_age=snap_age,
                  era="fixture", attributes=a)


# Seed objects reused from the Phase-1 known fixtures.
KNOWN_LEGENDS = {lg.id: lg for lg in load_legends(FIXTURES / "legends.known.json", CONFIG).legends}
KNOWN_PLAYERS = {p.name: p for p in load_players(FIXTURES / "players.known.csv", CONFIG).players}

DEF_IDEAL = KNOWN_LEGENDS["defender_ideal"]   # DC
STR_IDEAL = KNOWN_LEGENDS["striker_ideal"]    # ST
CLEAR_DEF = KNOWN_PLAYERS["Clear Defender"]   # DC, age 18
CLEAR_STR = KNOWN_PLAYERS["Clear Striker"]    # ST, age 18

# Extra DC legends so a pool can reach n>=3 (confident) and be sliced to n=1 / n=2.
DC_MARKER = legend("dc_marker", "Marker", "DC", 18,
                   {"Marking": 18, "Tackling": 17, "Positioning": 16, "Heading": 15,
                    "Strength": 14, "Pace": 12})
DC_ANTICIPATOR = legend("dc_anticipator", "Anticipator", "DC", 17,
                        {"Anticipation": 18, "Positioning": 17, "Composure": 15,
                         "Marking": 14, "Tackling": 13})
DC_ATHLETE = legend("dc_athlete", "Athlete", "DC", 19,
                    {"Pace": 18, "Strength": 17, "Jumping Reach": 16, "Tackling": 14,
                     "Marking": 13})
DC_POOL3 = [DEF_IDEAL, DC_MARKER, DC_ANTICIPATOR]  # n=3, confident


def scoring(**over) -> ScoringConfig:
    # The C# port exercises the Phase 1 similarity contract.
    phase_one = {"calibration": "effective_range", "min_pool_for_confident": 3}
    return dataclasses.replace(CONFIG.scoring, **(phase_one | over))


# -- the case matrix ----------------------------------------------------------
# Each case is a self-contained universe (its own players + legends + scoring), so the
# calibrator is rebuilt per case from exactly those inputs -- mirroring evaluate_all.

CASES: list[dict] = []


def add(cid, description, players, legends, sc):
    CASES.append({"id": cid, "description": description,
                  "players": players, "legends": legends, "scoring": sc})


# 1. metric x calibration matrix (6) -- same DC universe under every combination, so any
#    difference is purely the metric/calibration branch. n=3 pool (confident, not thin).
for metric in ("weighted_euclidean", "weighted_cosine"):
    for calib in ("full_range", "effective_range", "zscore"):
        add(f"matrix__{metric}__{calib}",
            f"{metric} x {calib} over a confident DC pool (Clear Defender vs n=3)",
            [CLEAR_DEF], DC_POOL3, scoring(metric=metric, calibration=calib))

# 2. age window: 14 and 21 filtered; 15 and 20 boundaries eligible and scored.
add("age_boundaries",
    "age min/max boundaries eligible; under-min and over-max filtered",
    [player("Age14 CB", 14, "D (C)", ["DC"], {"Marking": 16, "Tackling": 15}),
     player("Age15 CB", 15, "D (C)", ["DC"], {"Marking": 16, "Tackling": 15}),
     player("Age20 CB", 20, "D (C)", ["DC"], {"Marking": 16, "Tackling": 15}),
     player("Age21 CB", 21, "D (C)", ["DC"], {"Marking": 16, "Tackling": 15})],
    DC_POOL3, scoring())

# 3. note "position unmapped" -- no resolved groups.
add("position_unmapped",
    "player with no resolved position groups",
    [player("Mystery Kid", 18, "Sweeper Keeper Deluxe!!", [], {"Marking": 16})],
    DC_POOL3, scoring())

# 4. note "insufficient data" -- a single known attribute, below the 70% known-weight floor.
add("insufficient_data",
    "DC player with one known attribute -> below min_known_weight_pct",
    [player("Sparse CB", 18, "D (C)", ["DC"], {"Marking": 15}, full=False)],
    DC_POOL3, scoring())

# 5. note "no legends in position group" -- pool empty for the player's group.
add("no_legends_in_group",
    "DM player but only DC legends exist (had_pool False)",
    [player("Holding Mid", 18, "DM", ["DM"], {"Tackling": 16, "Positioning": 16})],
    DC_POOL3, scoring())

# 6. note "no strong comparison" -- flat profile, strict gate.
add("no_strong_comparison",
    "flat mediocre DC player under min_similarity=0.99",
    [player("Average Joe", 18, "D (C)", ["DC"])],
    DC_POOL3, scoring(min_similarity=0.99))

# 7. thin pool n=1 -- sole candidate, percentile None.
add("thin_pool_n1",
    "single legend in pool -> pool_size 1, percentile None (sole candidate)",
    [CLEAR_DEF], [DEF_IDEAL], scoring())

# 8. thin pool n=2 -- percentile defined (0 and 100) but still flagged thin.
add("thin_pool_n2",
    "two legends -> pool_size 2, percentile {0,100}, thin_pool True",
    [CLEAR_DEF], [DEF_IDEAL, DC_MARKER], scoring())

# 9. partial but sufficient -- drop low-weight attrs, keep the heavy ones above the floor.
add("partial_sufficient",
    "DC player missing several low-weight attrs but above the 70% floor (sufficient)",
    [player("Partial CB", 18, "D (C)", ["DC"],
            {"Corners": None, "Crossing": None, "Free Kick Taking": None,
             "Long Throws": None, "Penalty Taking": None, "Long Shots": None,
             "Marking": 17, "Tackling": 16, "Positioning": 16})],
    DC_POOL3, scoring())

# 10. squad percentile across multiple scored players (m>1).
add("squad_percentile_multi",
    "three scored players -> cross-player squad percentile computed",
    [CLEAR_DEF, CLEAR_STR,
     player("Backup CB", 18, "D (C)", ["DC"], {"Marking": 12, "Tackling": 12})],
    [DEF_IDEAL, DC_MARKER, STR_IDEAL], scoring())

# 11. single scored player -> squad percentile None.
add("squad_percentile_single",
    "one scored player -> squad_percentile None",
    [CLEAR_DEF], DC_POOL3, scoring())

# 12. weighted-cosine zero/degenerate-norm guard. The player sits at the per-attribute
#     observed minimum on every attribute, so effective_range normalises its whole vector
#     to 0 -> cosine norm is 0 -> the guard must return 0.0 (never NaN; NaN sorts
#     differently in Python vs C#). (Note: under this zscore impl the universe mean maps to
#     0.5, not 0, so the genuine zero-vector path is the effective_range floor, used here.)
add("cosine_degenerate_norm",
    "cosine with a player at the observed min on every attr -> zero vector -> guarded 0.0",
    [player("Floor CB", 18, "D (C)", ["DC"], base=5.0)],
    [legend("dc_hi1", "Hi1", "DC", 18, base=8.0),
     legend("dc_hi2", "Hi2", "DC", 18, {"Marking": 18, "Tackling": 16}, base=10.0)],
    scoring(metric="weighted_cosine", calibration="effective_range"))


# -- serialization ------------------------------------------------------------

def ser_scoring(sc: ScoringConfig) -> dict:
    er = sc.effective_range
    return {
        "metric": sc.metric,
        "calibration": sc.calibration,
        "effective_range": {
            "per_attribute": er.per_attribute,
            "fallback_min": er.fallback_min,
            "fallback_max": er.fallback_max,
            "min_span": er.min_span,
        },
        "min_age": sc.min_age,
        "max_age": sc.max_age,
        "min_similarity": sc.min_similarity,
        "min_known_weight_pct": sc.min_known_weight_pct,
        "min_pool_for_confident": sc.min_pool_for_confident,
    }


def ser_player(p: Player) -> dict:
    return {"name": p.name, "age": p.age, "position_raw": p.position_raw,
            "groups": list(p.groups), "attributes": dict(p.attributes)}


def ser_legend(lg: Legend) -> dict:
    return {"id": lg.id, "name": lg.name, "position_group": lg.position_group,
            "snapshot_age": lg.snapshot_age, "attributes": dict(lg.attributes)}


def group_weights() -> dict[str, list]:
    """Per-group weight vectors as ORDERED [attr, weight] pairs (attributes_for_group order).

    Pinning the order pins the summation order so cross-language float drift stays
    sub-1e-12. These are config output (not engine), fed to the C# port as data.
    """
    out: dict[str, list] = {}
    for group in CONFIG.position_map.groups:
        attrs = CONFIG.namespace.attributes_for_group(group)
        vec = CONFIG.weights.vector(group, attrs)
        out[group] = [[attr, vec[attr]] for attr in attrs]
    return out


def ser_match(m) -> dict:
    return {
        "legend_id": m.legend_id,
        "similarity": m.similarity,
        "rank": m.rank,
        "percentile": m.percentile,
        "pool_size": m.pool_size,
        "known_weight_pct": m.known_weight_pct,
        "age_gap": m.age_gap,
        "contributions": [
            {"attribute": c.attribute, "support": c.support, "distance_share": c.distance_share}
            for c in m.contributions
        ],
    }


def expected_for(case: dict) -> dict:
    cfg = dataclasses.replace(CONFIG, scoring=case["scoring"])
    evals = evaluate_all(case["players"], case["legends"], cfg)
    out: dict[str, dict] = {}
    for ev in evals:
        # Phase 1 had no headline eligibility policy. Its original "strong_match"
        # meant that the closest style met the absolute similarity threshold.
        strong_style = bool(ev.best and ev.best.similarity >= cfg.scoring.min_similarity)
        note = ("" if strong_style else "no strong comparison") if ev.best else ev.note
        out[ev.player.name] = {
            "note": note,
            "age_eligible": ev.age_eligible,
            "strong_match": strong_style,
            "squad_percentile": ev.squad_percentile,
            "thin_pool": ev.thin_pool,
            "best": ev.best.legend_id if ev.best else None,
            "best_group": ev.best.group if ev.best else None,
            "groups": {g: [ser_match(m) for m in res] for g, res in ev.group_results.items()},
        }
    return out


def build_cases_doc() -> dict:
    return {
        "group_weights": group_weights(),
        "cases": [
            {
                "id": c["id"],
                "description": c["description"],
                "scoring": ser_scoring(c["scoring"]),
                "players": [ser_player(p) for p in c["players"]],
                "legends": [ser_legend(lg) for lg in c["legends"]],
            }
            for c in CASES
        ],
    }


def build_expected_doc() -> dict:
    return {c["id"]: expected_for(c) for c in CASES}


def render(doc: dict) -> str:
    """The exact on-disk text for a fixture doc (used by the round-trip test too)."""
    return json.dumps(doc, indent=2) + "\n"


def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (FIXTURES / "engine_cases.json").write_text(render(build_cases_doc()), encoding="utf-8")
    (FIXTURES / "engine_expected.json").write_text(render(build_expected_doc()), encoding="utf-8")
    print(f"wrote {len(CASES)} cases to {FIXTURES / 'engine_cases.json'}")
    print(f"wrote expected outputs to {FIXTURES / 'engine_expected.json'}")


if __name__ == "__main__":
    main()
