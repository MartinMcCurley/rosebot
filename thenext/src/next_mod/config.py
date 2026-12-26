"""Typed loaders for the engine config files (weights, column map, scoring).

The attribute namespace and position map live in ``attributes.py``; everything else
that tunes behaviour is loaded here so the engine can stay a set of pure functions that
receive plain values.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .attributes import AttributeNamespace, PositionMap, _read_json
from .errors import ConfigError

VALID_METRICS = ("weighted_euclidean", "weighted_cosine")
VALID_CALIBRATIONS = ("full_range", "effective_range", "zscore")
DEFAULT_TIERS = {"club_favourite": 145, "club_great": 160, "world_class": 170, "all_time": 180}


@dataclass(frozen=True)
class WeightProfiles:
    """Per-position relative weights (ROADMAP 4.3)."""

    default_base: float
    profiles: dict[str, dict[str, float]]

    @classmethod
    def load(cls, path: str | Path, namespace: AttributeNamespace) -> "WeightProfiles":
        data = _read_json(path)
        try:
            default_base = float(data["default_base"])
            raw_profiles = data["profiles"]
        except KeyError as exc:
            raise ConfigError(
                f"weights.json is missing '{exc.args[0]}' in {path}"
            ) from exc
        if default_base <= 0:
            raise ConfigError(f"weights.json default_base must be > 0 (got {default_base})")

        profiles: dict[str, dict[str, float]] = {}
        for group, weights in raw_profiles.items():
            clean: dict[str, float] = {}
            for attr, w in weights.items():
                if attr.startswith("_"):  # metadata markers like _derived
                    continue
                namespace.require_known(attr, context=f"weights.json profile '{group}'")
                clean[attr] = float(w)
            profiles[group] = clean
        return cls(default_base=default_base, profiles=profiles)

    def weight_for(self, group: str, attribute: str) -> float:
        """Weight of ``attribute`` for ``group`` (default_base if unlisted)."""
        return self.profiles.get(group, {}).get(attribute, self.default_base)

    def vector(self, group: str, attributes: tuple[str, ...]) -> dict[str, float]:
        """A {attribute: weight} map over the given attribute set for ``group``."""
        return {attr: self.weight_for(group, attr) for attr in attributes}


@dataclass(frozen=True)
class ColumnMap:
    """Player Export headers -> canonical names (ROADMAP 3.3)."""

    meta: dict[str, str]
    attributes: dict[str, str]

    @classmethod
    def load(cls, path: str | Path) -> "ColumnMap":
        data = _read_json(path)
        meta = data.get("meta", {})
        attrs = data.get("attributes", {})
        if not attrs:
            raise ConfigError(
                f"column_map.json has no 'attributes' mapping in {path}; it must map "
                f"export headers to canonical attribute names."
            )
        return cls(meta=dict(meta), attributes=dict(attrs))


@dataclass(frozen=True)
class EffectiveRange:
    source: str = "observed"
    per_attribute: bool = True
    fallback_min: float = 1.0
    fallback_max: float = 20.0
    min_span: float = 2.0


@dataclass(frozen=True)
class CrossPosition:
    enabled: bool = False
    penalty: float = 0.7


@dataclass(frozen=True)
class ScoringConfig:
    """Engine knobs (ROADMAP 4). All have safe defaults so a partial file still loads."""

    metric: str = "weighted_euclidean"
    calibration: str = "full_range"
    effective_range: EffectiveRange = field(default_factory=EffectiveRange)
    min_age: int = 15
    max_age: int = 20
    min_similarity: float = 0.80
    min_known_weight_pct: float = 0.70
    min_pool_for_confident: int = 2
    top_n: int = 3
    cross_position: CrossPosition = field(default_factory=CrossPosition)
    min_pa: int = 145
    tier_floors: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_TIERS))
    min_winner_margin: float = 0.02
    max_labels_per_legend: int = 3

    @classmethod
    def load(cls, path: str | Path) -> "ScoringConfig":
        data = _read_json(path)
        cfg = cls(
            metric=data.get("metric", cls.metric),
            calibration=data.get("calibration", cls.calibration),
            effective_range=EffectiveRange(**_strip_comments(data.get("effective_range", {}))),
            min_age=int(data.get("min_age", cls.min_age)),
            max_age=int(data.get("max_age", cls.max_age)),
            min_similarity=float(data.get("min_similarity", cls.min_similarity)),
            min_known_weight_pct=float(data.get("min_known_weight_pct", cls.min_known_weight_pct)),
            min_pool_for_confident=data.get("min_pool_for_confident", cls.min_pool_for_confident),
            top_n=int(data.get("top_n", cls.top_n)),
            cross_position=CrossPosition(**_strip_comments(data.get("cross_position", {}))),
            min_pa=data.get("min_pa", cls.min_pa),
            tier_floors=data.get("tier_floors", dict(DEFAULT_TIERS)),
            min_winner_margin=data.get("min_winner_margin", cls.min_winner_margin),
            max_labels_per_legend=data.get("max_labels_per_legend", cls.max_labels_per_legend),
        )
        cfg.validate()
        return cfg

    def validate(self) -> None:
        if type(self.min_pa) is not int or not 1 <= self.min_pa <= 200:
            raise ConfigError(f"scoring.json min_pa must be an integer in 1..200 (got {self.min_pa})")
        if not isinstance(self.tier_floors, dict) or "club_favourite" not in self.tier_floors:
            raise ConfigError("scoring.json tier_floors must define the club_favourite default tier.")
        for tier, floor in self.tier_floors.items():
            if not isinstance(tier, str) or not tier.strip() or type(floor) is not int or not 1 <= floor <= 200:
                raise ConfigError(f"Invalid scoring.json tier_floors entry {tier!r}: {floor!r}.")
        if type(self.min_winner_margin) not in (int, float) or not 0 < self.min_winner_margin <= 1:
            raise ConfigError("scoring.json min_winner_margin must be greater than zero and at most one.")
        if type(self.min_pool_for_confident) is not int or self.min_pool_for_confident < 2:
            raise ConfigError("scoring.json min_pool_for_confident must be an integer of at least 2.")
        if type(self.max_labels_per_legend) is not int or self.max_labels_per_legend < 1:
            raise ConfigError("scoring.json max_labels_per_legend must be a positive integer.")
        if self.metric not in VALID_METRICS:
            raise ConfigError(
                f"scoring.json metric '{self.metric}' is invalid "
                f"(expected one of {', '.join(VALID_METRICS)})"
            )
        if self.calibration not in VALID_CALIBRATIONS:
            raise ConfigError(
                f"scoring.json calibration '{self.calibration}' is invalid "
                f"(expected one of {', '.join(VALID_CALIBRATIONS)})"
            )
        if not 0.0 <= self.min_similarity <= 1.0:
            raise ConfigError(
                f"scoring.json min_similarity must be in 0..1 (got {self.min_similarity})"
            )
        if not 0.0 < self.min_known_weight_pct <= 1.0:
            raise ConfigError(
                f"scoring.json min_known_weight_pct must be in (0, 1] "
                f"(got {self.min_known_weight_pct})"
            )
        if self.min_age > self.max_age:
            raise ConfigError(
                f"scoring.json min_age ({self.min_age}) must be <= max_age ({self.max_age})"
            )


@dataclass(frozen=True)
class Config:
    """All loaded config, resolved from a config directory."""

    namespace: AttributeNamespace
    weights: WeightProfiles
    column_map: ColumnMap
    scoring: ScoringConfig
    position_map: PositionMap

    @classmethod
    def from_dir(cls, config_dir: str | Path) -> "Config":
        d = Path(config_dir)
        if not d.is_dir():
            raise ConfigError(f"Config directory not found: {d}")
        namespace = AttributeNamespace.load(d / "attributes.json")
        return cls(
            namespace=namespace,
            weights=WeightProfiles.load(d / "weights.json", namespace),
            column_map=ColumnMap.load(d / "column_map.json"),
            scoring=ScoringConfig.load(d / "scoring.json"),
            position_map=PositionMap.load(d / "position_map.json"),
        )


def _strip_comments(d: dict) -> dict:
    """Drop JSON '_comment'/underscore keys before passing kwargs to a dataclass."""
    return {k: v for k, v in d.items() if not k.startswith("_")}


# Re-export for callers that only need raw JSON reads.
__all__ = [
    "WeightProfiles",
    "ColumnMap",
    "ScoringConfig",
    "EffectiveRange",
    "CrossPosition",
    "Config",
    "json",
]
