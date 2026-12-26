"""Translate Rosebot v1 shortlist snapshots into comparison inputs."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .config import Config
from .errors import ValidationError
from .models import Player


# Rosebot scouting uses 15/20 as its established-position cutoff.
ESTABLISHED_POSITION = 15
FM_POSITIONS = {
    "GK": "GK", "DL": "D (L)", "DC": "D (C)", "DR": "D (R)",
    "WBL": "WB (L)", "WBR": "WB (R)", "DM": "DM",
    "ML": "M (L)", "MC": "M (C)", "MR": "M (R)",
    "AML": "AM (L)", "AMC": "AM (C)", "AMR": "AM (R)", "ST": "ST",
}
ATTRIBUTE_ALIASES = {"FreeKicks": "Free Kick Taking", "TendencyToPunch": "Punching"}


def _optional_integer(value: object, upper: int, field: str) -> int | None:
    if value is None:
        return None
    if type(value) is not int or not 0 <= value <= upper:
        raise ValidationError(f"{field} must be an integer from 0 to {upper} or null.")
    return value or None  # Zero denotes an unknown rating.


def _ratings(record: dict, field: str, name: str) -> dict[str, int | None]:
    values = record.get(field)
    if values is None:
        return {}
    if not isinstance(values, dict):
        raise ValidationError(f"{name}: expected an object for '{field}'.")
    return {
        key: _optional_integer(value, 20, f"{name} {field}.{key}")
        for key, value in values.items()
    }


def _potential(value: object, name: str) -> int | None:
    # Some FM27 reads contain unresolved integer PA sentinels.
    if type(value) is int and not 1 <= value <= 200:
        return None
    return _optional_integer(value, 200, f"{name} PA")


def _document(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValidationError(f"Invalid Rosebot shortlist JSON in {path}: {exc}") from exc
    if not isinstance(document, dict) or document.get("format") != "rosebot-shortlist":
        raise ValidationError(f"Expected a rosebot-shortlist object in {path}.")
    if type(document.get("version")) is not int or document["version"] != 1:
        raise ValidationError(f"Unsupported Rosebot shortlist version in {path}. Expected version 1.")
    records = document.get("players")
    if not isinstance(records, list) or not 1 <= len(records) <= 500:
        raise ValidationError("Expected a Rosebot v1 shortlist with 1 to 500 players.")
    if not all(isinstance(row, dict) for row in records):
        raise ValidationError(f"Expected a player object for each row of {path}.")
    return document


def _capture_identity(document: dict, path: Path) -> tuple[str, str]:
    scope = document.get("scope")
    if not isinstance(scope, str) or not scope.strip():
        raise ValidationError(f"Multiple shortlist parts require a nonempty career scope in {path}.")
    envelope_date = document.get("game_date")
    dates = [row.get("captured") or envelope_date for row in document["players"]]
    if envelope_date is not None:
        dates.append(envelope_date)
    observed = dates[0]
    try:
        if not isinstance(observed, str) or date.fromisoformat(observed).isoformat() != observed:
            raise ValueError
    except ValueError:
        raise ValidationError(f"Expected an in-game capture date in YYYY-MM-DD format in {path}.") from None
    if any(value != observed for value in dates):
        raise ValidationError(f"Players in {path} must share one in-game capture date.")
    return scope, observed


def read_shortlists(paths: list[Path], config: Config) -> list[Player]:
    """Load one player cohort and validate scope, in-game date and keys across parts."""
    records = []
    identity = None
    for path in paths:
        document = _document(path)
        if len(paths) > 1:
            current = _capture_identity(document, path)
            if identity is not None and current != identity:
                raise ValidationError(f"Shortlist parts must have the same career scope and in-game capture date: {path}.")
            identity = current
        records.extend(document["players"])
    return players_from_records(records, config)


def read_shortlist(path: Path, config: Config) -> list[Player]:
    return read_shortlists([path], config)


def players_from_records(records: list[dict], config: Config) -> list[Player]:
    """Read a full cohort of portable player rows, including the stable career keys."""
    canonical = {name.replace(" ", "").casefold(): name for name in config.namespace.all_names}
    for alias, name in ATTRIBUTE_ALIASES.items():
        if name in config.namespace.all_names:
            canonical[alias.casefold()] = name
    seen_keys: set[str] = set()
    players: list[Player] = []
    for index, record in enumerate(records, 1):
        if not isinstance(record, dict):
            raise ValidationError(f"Shortlist player #{index} must be an object.")
        key = record.get("key")
        if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{24}", key) or key in seen_keys:
            raise ValidationError(f"Shortlist player #{index} has an invalid or duplicate player key.")
        seen_keys.add(key)
        uid = record.get("uid")
        if type(uid) is not int or not 0 <= uid <= 0xffffffff:
            raise ValidationError(f"Shortlist player #{index} has an invalid UID.")
        name = record.get("name")
        if not isinstance(name, str) or not name.strip():
            name = f"uid {uid}"

        familiarity = _ratings(record, "positions", name)
        positions = sorted(
            (code for code, rating in familiarity.items() if rating and rating >= ESTABLISHED_POSITION),
            key=lambda code: (-familiarity[code], code),
        )
        groups = dict.fromkeys(
            group for code in positions
            for group in config.position_map.resolve(FM_POSITIONS.get(code, code))
        )
        attributes = {}
        for raw_name, value in _ratings(record, "attributes", name).items():
            attribute = canonical.get(raw_name.replace(" ", "").casefold())
            if attribute is not None:
                attributes[attribute] = value
        players.append(Player(
            name=name.strip(), age=_optional_integer(record.get("age"), 120, f"{name} age"),
            potential_ability=_potential(record.get("pa"), name),
            position_raw=", ".join(positions), groups=list(groups), attributes=attributes,
            requires_potential=True, key=key, uid=uid, club=str(record.get("club") or ""),
        ))
    return players
