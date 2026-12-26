"""Core data models for The Next... .

`Player` represents a Rosebot shortlist snapshot or a tabular export.
Attribute keys are always canonical names from
`config/attributes.json`; a missing/unknown value is represented as ``None`` (never
zero-filled -- see ROADMAP 4.4).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Player:
    """A young player read from a Player Export (CSV or HTML)."""

    name: str
    age: int | None
    position_raw: str
    groups: list[str] = field(default_factory=list)
    attributes: dict[str, float | None] = field(default_factory=dict)
    potential_ability: int | None = None
    requires_potential: bool = False
    uid: int | None = None
    key: str = ""
    club: str = ""

    @property
    def checks_potential(self) -> bool:
        return self.requires_potential or self.potential_ability is not None

    def known_attributes(self) -> dict[str, float]:
        """Attributes with a present (non-None) value."""
        return {k: v for k, v in self.attributes.items() if v is not None}


@dataclass
class Legend:
    """A reference legend at a young snapshot age (user-supplied, ROADMAP 3.2)."""

    id: str
    name: str
    position_group: str
    snapshot_age: int | None
    era: str = ""
    attributes: dict[str, float] = field(default_factory=dict)
    tier: str = "club_favourite"
    min_pa: int | None = None
    reference_kind: str = "unverified"
    source: str = ""
    player_key: str = ""

    @property
    def sourced_youth(self) -> bool:
        return (self.reference_kind in {"historical", "career"} and bool(self.source)
                and self.snapshot_age is not None and 15 <= self.snapshot_age <= 21)


@dataclass
class AttributeContribution:
    """How a single attribute drove (or hurt) a comparison.

    ``player_value``/``legend_value`` are the RAW 1-20 values (for display). ``support``
    ranks "driving" attributes: weight x agreement, where agreement = 1 - |normalized
    difference|; high support = a strong, heavily-weighted, agreeing attribute.
    ``distance_share`` is the share of the total weighted squared distance this attribute
    accounts for; high share = where the two profiles diverge most.
    """

    attribute: str
    player_value: float
    legend_value: float
    weight: float
    support: float
    distance_share: float


@dataclass
class MatchResult:
    """One player-vs-legend comparison outcome."""

    legend_id: str
    legend_name: str
    group: str
    similarity: float
    rank: int | None = None
    percentile: float | None = None
    pool_size: int = 0
    known_weight_pct: float = 1.0
    age_gap: int | None = None
    sufficient_data: bool = True
    contributions: list[AttributeContribution] = field(default_factory=list)
    legend_era: str = ""
    tier: str = ""
    min_pa: int = 0
    reference_kind: str = "unverified"
    source: str = ""
    sourced_youth: bool = False

    @property
    def thin_pool(self) -> bool:
        return self.pool_size <= 2

    @property
    def similarity_pct(self) -> float:
        return round(self.similarity * 100.0, 1)
