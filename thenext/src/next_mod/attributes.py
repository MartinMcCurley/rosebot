"""Canonical FM attribute namespace and FM position-string parsing.

This is the single source of truth both datasets must agree on (ROADMAP 3.1). The
namespace is loaded from ``config/attributes.json`` and every dataset value is validated
against the attribute set appropriate to its position group (outfield vs goalkeeper).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .errors import AttributeNameError, ConfigError

# Groups whose comparison uses the goalkeeping attribute set instead of technical.
GK_GROUPS = frozenset({"GK"})


@dataclass(frozen=True)
class AttributeNamespace:
    """The canonical attribute lists and the per-group attribute sets derived from them."""

    technical: tuple[str, ...]
    mental: tuple[str, ...]
    physical: tuple[str, ...]
    goalkeeping: tuple[str, ...]

    @classmethod
    def load(cls, path: str | Path) -> "AttributeNamespace":
        data = _read_json(path)
        try:
            ns = cls(
                technical=tuple(data["technical"]),
                mental=tuple(data["mental"]),
                physical=tuple(data["physical"]),
                goalkeeping=tuple(data["goalkeeping"]),
            )
        except KeyError as exc:
            raise ConfigError(
                f"attributes.json is missing the '{exc.args[0]}' category "
                f"(expected technical, mental, physical, goalkeeping) in {path}"
            ) from exc
        ns._check_no_duplicates(path)
        return ns

    # -- attribute sets -------------------------------------------------------

    @property
    def outfield(self) -> tuple[str, ...]:
        """Outfield attribute set = technical + mental + physical."""
        return self.technical + self.mental + self.physical

    @property
    def goalkeeper(self) -> tuple[str, ...]:
        """Goalkeeper attribute set = goalkeeping + mental + physical (Technical swapped)."""
        return self.goalkeeping + self.mental + self.physical

    @property
    def all_names(self) -> frozenset[str]:
        return frozenset(self.technical + self.mental + self.physical + self.goalkeeping)

    def attributes_for_group(self, group: str) -> tuple[str, ...]:
        """The attribute set used when comparing within a position ``group``."""
        return self.goalkeeper if group in GK_GROUPS else self.outfield

    def is_known(self, name: str) -> bool:
        return name in self.all_names

    def require_known(self, name: str, *, context: str = "") -> None:
        """Raise a clear error if ``name`` is not a canonical attribute."""
        if not self.is_known(name):
            where = f" in {context}" if context else ""
            raise AttributeNameError(
                f"Unknown attribute '{name}'{where}. It is not in the canonical FM "
                f"namespace (config/attributes.json). Check spelling/casing, e.g. "
                f"'Off the Ball', 'Work Rate', 'Jumping Reach'."
            )

    # -- internals ------------------------------------------------------------

    def _check_no_duplicates(self, path: str | Path) -> None:
        seen: set[str] = set()
        dupes: set[str] = set()
        for name in self.technical + self.mental + self.physical + self.goalkeeping:
            if name in seen:
                dupes.add(name)
            seen.add(name)
        if dupes:
            raise ConfigError(
                f"attributes.json contains duplicate attribute name(s): "
                f"{', '.join(sorted(dupes))} ({path})"
            )


# -- Position parsing ---------------------------------------------------------

# Per-role fallback: how each side letter maps to a group when a raw position
# string is not an explicit key in position_map.json.
#   D  -> C=DC,  R/L=DLR  (union)
#   AM -> C=AMC, R/L=AMLR (union)
#   M  -> central-dominant: any C => MC only; pure R/L => AMLR
#   WB -> DLR ;  DM -> DM ;  ST/F -> ST ;  GK -> GK
_ROLE_TOKEN = re.compile(r"^\s*([A-Za-z/]+?)\s*(?:\(([A-Za-z]+)\))?\s*$")


@dataclass(frozen=True)
class PositionMap:
    """FM raw position strings -> canonical groups (ROADMAP 3.4)."""

    groups: tuple[str, ...]
    explicit: dict[str, tuple[str, ...]]

    @classmethod
    def load(cls, path: str | Path) -> "PositionMap":
        data = _read_json(path)
        try:
            groups = tuple(data["groups"])
            raw_map = data["map"]
        except KeyError as exc:
            raise ConfigError(
                f"position_map.json is missing '{exc.args[0]}' in {path}"
            ) from exc
        explicit: dict[str, tuple[str, ...]] = {}
        known = set(groups)
        for raw, gs in raw_map.items():
            for g in gs:
                if g not in known:
                    raise ConfigError(
                        f"position_map.json maps '{raw}' to unknown group '{g}' "
                        f"(known groups: {', '.join(groups)}) in {path}"
                    )
            explicit[_normalize_pos(raw)] = tuple(dict.fromkeys(gs))
        return cls(groups=groups, explicit=explicit)

    def resolve(self, position_raw: str) -> list[str]:
        """Resolve an FM position string to canonical groups.

        A string can legitimately resolve to several groups (utility players). Returns
        an empty list when the string cannot be mapped (caller reports 'position unmapped').
        Compound strings like 'M/AM (RC)' are split on '/' and unioned.
        """
        if not position_raw:
            return []
        key = _normalize_pos(position_raw)
        if key in self.explicit:
            return list(self.explicit[key])

        match = _ROLE_TOKEN.match(position_raw)
        if not match:
            return []
        roles_part, sides_part = match.group(1), match.group(2) or ""
        sides = sides_part.upper()
        out: list[str] = []
        for role in roles_part.upper().split("/"):
            out.extend(self._fallback_for(role, sides))
        # de-dupe, preserve order
        return list(dict.fromkeys(out))

    def _fallback_for(self, role: str, sides: str) -> list[str]:
        has_c = "C" in sides
        has_wide = "R" in sides or "L" in sides
        no_side = not sides
        if role == "GK":
            return ["GK"]
        if role == "DM":
            return ["DM"]
        if role in ("ST", "F"):
            return ["ST"]
        if role == "WB":
            return ["DLR"]
        if role == "D":
            groups = []
            if has_c:
                groups.append("DC")
            if has_wide:
                groups.append("DLR")
            return groups or (["DC"] if no_side else [])
        if role == "AM":
            groups = []
            if has_c or no_side:
                groups.append("AMC")
            if has_wide:
                groups.append("AMLR")
            return groups
        if role == "M":
            # central-dominant: any C => MC only; pure wide => AMLR
            if has_c or no_side:
                return ["MC"]
            if has_wide:
                return ["AMLR"]
            return []
        return []


def _normalize_pos(s: str) -> str:
    """Collapse whitespace and uppercase so 'd (c)' == 'D  (C)'."""
    return re.sub(r"\s+", " ", s.strip()).upper()


def _read_json(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"Config file not found: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {p}: {exc}") from exc
