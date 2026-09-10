"""Save/load discovered memory addresses to JSON."""

import json
import logging
from pathlib import Path

from .types import OffsetEntry

log = logging.getLogger(__name__)

DEFAULT_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "offsets" / "fm_offsets.json"


def load_offsets(path: Path = DEFAULT_PATH) -> dict[str, OffsetEntry]:
    """Load offset entries from JSON. Returns dict keyed by entry name."""
    if not path.exists():
        return {}

    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = {}
    for name, data in raw.items():
        entries[name] = OffsetEntry(
            name=name,
            address=data["address"],
            width=data["width"],
            last_value=data["last_value"],
            game_version=data.get("game_version", ""),
        )
    return entries


def save_offsets(entries: dict[str, OffsetEntry], path: Path = DEFAULT_PATH) -> None:
    """Save offset entries to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = {}
    for name, entry in entries.items():
        raw[name] = {
            "address": entry.address,
            "width": entry.width,
            "last_value": entry.last_value,
            "game_version": entry.game_version,
        }
    path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    log.info("Saved %d offsets to %s", len(entries), path)


def add_offset(
    name: str,
    address: int,
    width: int,
    value: int,
    path: Path = DEFAULT_PATH,
) -> None:
    """Add or update a single offset entry."""
    entries = load_offsets(path)
    entries[name] = OffsetEntry(
        name=name,
        address=hex(address),
        width=width,
        last_value=value,
    )
    save_offsets(entries, path)
