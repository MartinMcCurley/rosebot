"""Parse FM HTML export for ground truth player attribute values."""

import logging
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup

log = logging.getLogger(__name__)


@dataclass
class Player:
    name: str
    attributes: dict[str, int] = field(default_factory=dict)


def parse_fm_export(path: str | Path) -> list[Player]:
    """Parse an FM HTML squad/shortlist export and extract player attributes.

    FM exports a simple HTML table with player names and numeric attributes.
    Returns a list of Player objects with name and attribute dict.
    """
    path = Path(path)
    html = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")

    table = soup.find("table")
    if not table:
        raise ValueError(f"No table found in {path}")

    rows = table.find_all("tr")
    if len(rows) < 2:
        raise ValueError(f"Table has fewer than 2 rows in {path}")

    # First row is headers
    headers = [th.get_text(strip=True) for th in rows[0].find_all(["th", "td"])]

    players: list[Player] = []
    for row in rows[1:]:
        cells = [td.get_text(strip=True) for td in row.find_all("td")]
        if not cells:
            continue

        # First column is typically the player name
        name = cells[0] if cells else "Unknown"
        attrs: dict[str, int] = {}

        for i, val in enumerate(cells[1:], start=1):
            if i < len(headers):
                header = headers[i]
            else:
                header = f"col_{i}"

            # Only keep numeric values (attributes are integers 1-20)
            try:
                num = int(val)
                attrs[header] = num
            except (ValueError, TypeError):
                continue

        if attrs:
            players.append(Player(name=name, attributes=attrs))

    log.info("Parsed %d players from %s", len(players), path.name)
    return players
