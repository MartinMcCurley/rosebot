"""Data ingestion for player exports, Rosebot shortlists and legend references.

All inputs funnel through one adapter that produces a common ``list[Player]`` /
``list[Legend]`` with canonical attribute names. Export cells are coerced (ROADMAP 4.4/4.5):
a range like ``"12-16"`` becomes its midpoint (or missing), and stars/blanks/dashes/
non-numeric become missing.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .attributes import AttributeNamespace, PositionMap
from .config import ColumnMap, Config
from .errors import ColumnMappingError, ValidationError
from .models import Legend, Player
from .rosebot import read_shortlists

ATTR_MIN, ATTR_MAX = 1, 20
SNAPSHOT_WARN_LOW, SNAPSHOT_WARN_HIGH = 15, 21

_RANGE_RE = re.compile(r"^(\d+)\s*[-–—]\s*(\d+)$")  # 12-16, 12–16, 12—16
_MISSING_TOKENS = {"", "-", "--", "n/a", "na", "?", "tbd"}


@dataclass
class PlayerLoadResult:
    players: list[Player]
    warnings: list[str] = field(default_factory=list)
    unmapped_columns: list[str] = field(default_factory=list)


@dataclass
class LegendLoadResult:
    legends: list[Legend]
    warnings: list[str] = field(default_factory=list)


# -- cell coercion ------------------------------------------------------------

def coerce_attribute(raw: object, *, range_mode: str = "midpoint") -> float | None:
    """Coerce a raw export cell to a numeric attribute or ``None`` (missing).

    ``range_mode`` controls partially-scouted ranges: ``"midpoint"`` -> mean of the
    bounds; ``"missing"`` -> ``None``.
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if s.lower() in _MISSING_TOKENS:
        return None
    # Star ratings / fractions FM sometimes renders -> treat as missing.
    if s and set(s) <= set("*½★☆. "):
        return None
    m = _RANGE_RE.match(s)
    if m:
        if range_mode == "missing":
            return None
        lo, hi = int(m.group(1)), int(m.group(2))
        return (lo + hi) / 2.0
    try:
        return float(s)
    except ValueError:
        return None


# -- header resolution --------------------------------------------------------

def _resolve_header(header: str, column_map: ColumnMap, namespace: AttributeNamespace):
    """Return ``("meta"|"attr", canonical)`` or ``(None, header)`` if unmapped.

    Precedence: explicit column_map entries, then full-name identity (so FM's native
    HTML / rose-bot headers work unedited).
    """
    h = header.strip()
    if h in column_map.meta:
        return "meta", column_map.meta[h]
    if h in column_map.attributes:
        return "attr", column_map.attributes[h]
    # identity fallbacks
    if h in ("Name", "Age", "Position", "PA"):
        return "meta", h
    if namespace.is_known(h):
        return "attr", h
    return None, header


def _build_resolution(headers: list[str], config: Config):
    """Map each header once; return (meta_cols, attr_cols, unmapped)."""
    meta_cols: dict[str, int] = {}     # canonical meta name -> column index
    attr_cols: dict[str, int] = {}     # canonical attribute  -> column index
    unmapped: list[str] = []
    for idx, header in enumerate(headers):
        kind, canonical = _resolve_header(header, config.column_map, config.namespace)
        if kind == "meta":
            meta_cols.setdefault(canonical, idx)
        elif kind == "attr":
            attr_cols.setdefault(canonical, idx)
        elif header.strip():
            unmapped.append(header.strip())
    return meta_cols, attr_cols, unmapped


# -- players ------------------------------------------------------------------

def load_players(
    path: str | Path | list[Path],
    config: Config,
    *,
    range_mode: str = "midpoint",
) -> PlayerLoadResult:
    """Load one CSV/HTML export or one or more parts of a Rosebot v1 shortlist."""
    paths = [Path(p) for p in path] if isinstance(path, list) else [Path(path)]
    if not paths:
        raise ValidationError("At least one player input file is required.")
    for p in paths:
        if not p.is_file():
            raise ValidationError(f"Players file not found: {p}")
    if all(p.suffix.lower() == ".json" for p in paths):
        return PlayerLoadResult(players=read_shortlists(paths, config))
    if len(paths) > 1:
        raise ValidationError("Multiple player files must all be Rosebot shortlist JSON parts.")
    p = paths[0]
    suffix = p.suffix.lower()
    if suffix == ".csv":
        headers, rows = _read_csv_table(p)
    elif suffix in (".html", ".htm"):
        headers, rows = _read_html_table(p)
    else:
        raise ValidationError(
            f"Unsupported players file type '{suffix}' for {p}; expected .csv, .html or .json"
        )
    return _rows_to_players(headers, rows, config, range_mode)


def _rows_to_players(
    headers: list[str],
    rows: list[list[str]],
    config: Config,
    range_mode: str,
) -> PlayerLoadResult:
    meta_cols, attr_cols, unmapped = _build_resolution(headers, config)

    if "Name" not in meta_cols:
        raise ColumnMappingError(
            f"Could not find a 'Name' column. Mapped meta columns: "
            f"{sorted(meta_cols) or 'none'}. Available headers: {headers}. "
            f"Add the export's name header to column_map.json 'meta'."
        )

    warnings: list[str] = []
    if "Position" not in meta_cols:
        warnings.append(
            "No 'Position' column mapped; players cannot be matched within a position "
            "group and will be reported as 'position unmapped'."
        )
    has_pa = "PA" in meta_cols
    if "Age" not in meta_cols:
        warnings.append("No 'Age' column mapped; player ages are unknown.")
    if not attr_cols:
        raise ColumnMappingError(
            f"No attribute columns could be mapped from headers {headers}. "
            f"Check column_map.json (short codes) or that headers use canonical FM names."
        )

    pmap: PositionMap = config.position_map
    players: list[Player] = []
    for row in rows:
        def cell(i: int) -> str:
            return row[i] if i < len(row) else ""

        name = cell(meta_cols["Name"]).strip()
        if not name:
            continue  # skip blank rows
        age_cell = cell(meta_cols["Age"]) if "Age" in meta_cols else ""
        age = _integer_rating(age_cell, 120) if has_pa else _coerce_age(age_cell)
        potential = _integer_rating(cell(meta_cols["PA"]), 200) if has_pa else None
        position_raw = cell(meta_cols["Position"]).strip() if "Position" in meta_cols else ""
        groups = pmap.resolve(position_raw)
        if position_raw and not groups:
            warnings.append(f"{name}: position '{position_raw}' is unmapped.")

        attributes: dict[str, float | None] = {}
        for attr, idx in attr_cols.items():
            value = coerce_attribute(cell(idx), range_mode=range_mode)
            if value is not None and not (ATTR_MIN <= value <= ATTR_MAX):
                warnings.append(
                    f"{name}: {attr}={value} is outside {ATTR_MIN}-{ATTR_MAX}; treated as missing."
                )
                value = None
            attributes[attr] = value

        players.append(
            Player(
                name=name,
                age=age,
                position_raw=position_raw,
                groups=groups,
                attributes=attributes,
                potential_ability=potential,
                requires_potential=has_pa,
            )
        )

    if not players:
        raise ValidationError("No players found in the export (no rows with a name).")
    return PlayerLoadResult(players=players, warnings=warnings, unmapped_columns=unmapped)


def _coerce_age(raw: str) -> int | None:
    v = coerce_attribute(raw, range_mode="midpoint")
    return int(round(v)) if v is not None else None


def _integer_rating(raw: str, maximum: int) -> int | None:
    """Accept an observed whole number. Scouted ranges and stars are unknown."""
    value = coerce_attribute(raw, range_mode="missing")
    if value is None or not value.is_integer() or not 1 <= value <= maximum:
        return None
    return int(value)


# -- legends ------------------------------------------------------------------

def load_legends(path: str | Path, config: Config) -> LegendLoadResult:
    """Load and validate the user-supplied legends dataset (JSON or CSV)."""
    p = Path(path)
    if not p.exists():
        raise ValidationError(f"Legends file not found: {p}")
    suffix = p.suffix.lower()
    if suffix == ".json":
        records = _read_legends_json(p)
    elif suffix == ".csv":
        records = _read_legends_csv(p)
    else:
        raise ValidationError(
            f"Unsupported legends file type '{suffix}' for {p}; expected .json or .csv"
        )

    return legends_from_records(records, config)


def legends_from_records(records: list[dict], config: Config) -> LegendLoadResult:
    """Validate the same legend contract for files and Rosebot's career archive."""
    groups = set(config.position_map.groups)
    warnings: list[str] = []
    legends: list[Legend] = []
    seen_ids: set[str] = set()

    for i, rec in enumerate(records):
        where = f"legend #{i + 1}"
        if not isinstance(rec, dict):
            raise ValidationError(f"{where} must be an object.")
        lid = str(rec.get("id", "")).strip()
        name = str(rec.get("name", "")).strip()
        if not lid or not name:
            raise ValidationError(f"{where} is missing a required 'id' or 'name'.")
        if lid in seen_ids:
            raise ValidationError(f"Duplicate legend id '{lid}' ({where}).")
        seen_ids.add(lid)
        where = f"legend '{name}' ({lid})"
        tier = rec.get("tier") or "club_favourite"
        if not isinstance(tier, str) or tier not in config.scoring.tier_floors:
            raise ValidationError(f"{where} has unknown tier {tier!r}.")
        min_pa = rec.get("min_pa")
        if min_pa in ("", None):
            min_pa = None
        elif isinstance(min_pa, str) and re.fullmatch(r"[0-9]+", min_pa):
            min_pa = int(min_pa)
        if min_pa is not None and (type(min_pa) is not int or not 1 <= min_pa <= 200):
            raise ValidationError(f"{where} min_pa must be a whole number in 1..200.")
        source = rec.get("source", "")
        if not isinstance(source, str):
            raise ValidationError(f"{where} source must be text.")
        source = source.strip()
        reference_kind = rec.get("reference_kind") or ("historical" if source else "unverified")
        if reference_kind not in ("unverified", "illustrative", "historical", "career"):
            raise ValidationError(f"{where} has unknown reference_kind {reference_kind!r}.")
        player_key = rec.get("player_key", "")
        if reference_kind == "career" or player_key:
            if not isinstance(player_key, str) or not re.fullmatch(r"[a-f0-9]{24}", player_key):
                raise ValidationError(f"{where} must include a valid career player_key.")

        group = str(rec.get("position_group", "")).strip()
        if group not in groups:
            raise ValidationError(
                f"{where} has unknown position_group '{group}'. "
                f"Known groups: {', '.join(sorted(groups))}."
            )

        snapshot_age = _integer_rating(str(rec.get("snapshot_age", "")), 120)
        if snapshot_age is not None and not (SNAPSHOT_WARN_LOW <= snapshot_age <= SNAPSHOT_WARN_HIGH):
            warnings.append(
                f"{where} snapshot_age {snapshot_age} is outside the expected "
                f"{SNAPSHOT_WARN_LOW}-{SNAPSHOT_WARN_HIGH} window."
            )

        attrs_raw = rec.get("attributes", {})
        attributes = _validate_legend_attributes(attrs_raw, config.namespace, where)
        if not attributes:
            raise ValidationError(f"{where} has no usable attributes.")

        legends.append(
            Legend(
                id=lid,
                name=name,
                position_group=group,
                snapshot_age=snapshot_age,
                era=str(rec.get("era", "")).strip(),
                attributes=attributes, tier=tier, min_pa=min_pa, source=source,
                reference_kind=reference_kind, player_key=player_key,
            )
        )

    if not legends:
        raise ValidationError("No legends found in the reference dataset.")
    return LegendLoadResult(legends=legends, warnings=warnings)


def _validate_legend_attributes(attrs_raw, namespace: AttributeNamespace, where: str) -> dict[str, float]:
    if not isinstance(attrs_raw, dict):
        raise ValidationError(f"{where} 'attributes' must be a mapping of name -> value.")
    out: dict[str, float] = {}
    for name, value in attrs_raw.items():
        namespace.require_known(name, context=where)
        coerced = coerce_attribute(value, range_mode="missing")
        if coerced is None:
            continue  # blank/missing attribute in legend data is allowed
        if not (ATTR_MIN <= coerced <= ATTR_MAX):
            raise ValidationError(
                f"{where} attribute '{name}'={value} is out of range "
                f"({ATTR_MIN}-{ATTR_MAX})."
            )
        out[name] = float(coerced)
    return out


# -- raw table readers --------------------------------------------------------

def _read_csv_table(p: Path) -> tuple[list[str], list[list[str]]]:
    import pandas as pd
    # dtype=str + keep_default_na=False preserves "12-16" and blanks verbatim.
    df = pd.read_csv(p, dtype=str, keep_default_na=False)
    headers = [str(c) for c in df.columns]
    rows = df.astype(str).values.tolist()
    return headers, rows


def _read_html_table(p: Path) -> tuple[list[str], list[list[str]]]:
    """Parse the first HTML table (rose-bot's FM-export convention)."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(p.read_text(encoding="utf-8", errors="replace"), "html.parser")
    table = soup.find("table")
    if table is None:
        raise ValidationError(f"No <table> found in {p}.")
    tr = table.find_all("tr")
    if len(tr) < 2:
        raise ValidationError(f"HTML table in {p} has fewer than 2 rows.")
    headers = [c.get_text(strip=True) for c in tr[0].find_all(["th", "td"])]
    rows: list[list[str]] = []
    for r in tr[1:]:
        cells = [c.get_text(strip=True) for c in r.find_all(["td", "th"])]
        if cells:
            rows.append(cells)
    return headers, rows


def _read_legends_json(p: Path) -> list[dict]:
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid JSON in legends file {p}: {exc}") from exc
    if not isinstance(data, list):
        raise ValidationError(
            f"Legends JSON must be a list of legend objects (got {type(data).__name__})."
        )
    return data


def _read_legends_csv(p: Path) -> list[dict]:
    """CSV legends: meta columns id,name,position_group,snapshot_age,era + canonical attrs."""
    headers, rows = _read_csv_table(p)
    meta_keys = {"id", "name", "position_group", "snapshot_age", "era", "tier", "min_pa",
                 "source", "reference_kind", "player_key"}
    records: list[dict] = []
    for row in rows:
        rec: dict = {"attributes": {}}
        for col, val in zip(headers, row):
            key = str(col).strip()
            if key in meta_keys:
                rec[key] = val
            else:
                rec["attributes"][key] = val
        records.append(rec)
    return records
