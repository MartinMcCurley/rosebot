"""Resolve player names by joining on unique ID.

FM does not store a per-player name in memory - it composes one from its nation
name pools on demand (see docs/memory_mapping_player_attributes.md section 7).
So names have to come from outside, joined on the unique ID at record +660,
which never changes.

Scans rose-bot/names/ plus any folder listed in names/folders.txt (one path per
line), so an export saved straight into FM's own documents folder is picked up
without moving it. Formats:
  *.html          FM "Print Screen" -> Web Page
  *.rtf / *.txt   FM "Print Screen" -> Text, which is a pipe-delimited table
  *.csv           anything with a uid column and a name column

Column headers are matched loosely, so it does not matter whether FM calls the
column "UID", "Unique ID" or "Player UID".
"""

from __future__ import annotations

import csv
import glob
import html
import io
import json
import os
import re
from html.parser import HTMLParser

UID_HEADERS = ("uid", "unique id", "unique_id", "uniqueid", "player uid", "id")
NAME_HEADERS = ("name", "player", "player name", "full name")


class _Table(HTMLParser):
    """Collect every <table> as a list of rows of cell text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._rows, self._row, self._cell = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._rows = []
        elif tag == "tr" and self._rows is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "table" and self._rows is not None:
            if self._rows:
                self.tables.append(self._rows)
            self._rows = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self._rows.append(self._row)
            self._row = None
        elif tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _pick(headers, wanted):
    low = [h.strip().lower() for h in headers]
    for w in wanted:
        for i, h in enumerate(low):
            if h == w:
                return i
    for w in wanted:
        for i, h in enumerate(low):
            if w in h:
                return i
    return None


def _rows_from_html(text):
    p = _Table()
    try:
        p.feed(text)
    except Exception:
        pass
    return p.tables


def _rows_from_pipes(text):
    """FM's text export is a pipe-delimited table with +---+ rules."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if any(set(c) <= set("- ") for c in cells) and len(set("".join(cells))) <= 2:
            continue
        if cells:
            rows.append(cells)
    return [rows] if rows else []


def _rows_from_csv(text):
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return [[r for r in csv.reader(io.StringIO(text), dialect) if r]]


def parse_file(path):
    """Return {uid: name} for one export file."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return {}
    ext = os.path.splitext(path)[1].lower()
    if ext in (".html", ".htm"):
        tables = _rows_from_html(text)
    elif ext == ".csv":
        tables = _rows_from_csv(text)
    else:
        tables = _rows_from_pipes(text) or _rows_from_html(text) or _rows_from_csv(text)

    out = {}
    for rows in tables:
        if len(rows) < 2:
            continue
        head = rows[0]
        ui = _pick(head, UID_HEADERS)
        ni = _pick(head, NAME_HEADERS)
        if ui is None or ni is None or ui == ni:
            continue
        for r in rows[1:]:
            if len(r) <= max(ui, ni):
                continue
            raw = re.sub(r"[^0-9]", "", r[ui])
            if not raw:
                continue
            nm = html.unescape(r[ni]).strip()
            # FM sometimes prefixes a squad number: "44. Alex Mills"
            nm = re.sub(r"^\d+\.\s*", "", nm)
            if nm and not nm.isdigit():
                out[int(raw)] = nm
    return out


class NameBook:
    """All known uid -> name pairs, cached to disk."""

    def __init__(self, folder):
        self.folder = folder
        self.cache = os.path.join(folder, "_names.json")
        self.names = {}
        self.sources = []
        os.makedirs(folder, exist_ok=True)
        self.load()

    def load(self):
        if os.path.exists(self.cache):
            try:
                with open(self.cache, encoding="utf-8") as f:
                    self.names = {int(k): v for k, v in json.load(f).items()}
            except (OSError, ValueError):
                self.names = {}
        return self.names

    def folders(self):
        """The names folder, plus anything listed in names/folders.txt."""
        out = [self.folder]
        cfg = os.path.join(self.folder, "folders.txt")
        if os.path.exists(cfg):
            try:
                with open(cfg, encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and os.path.isdir(line):
                            out.append(line)
            except OSError:
                pass
        return out

    def rescan(self):
        """Re-read every export in every watched folder and rebuild the cache."""
        found, self.sources = {}, []
        for folder in self.folders():
            for pat in ("*.html", "*.htm", "*.rtf", "*.txt", "*.csv"):
                for path in sorted(glob.glob(os.path.join(folder, pat))):
                    base = os.path.basename(path)
                    if base.startswith("_") or base.lower() in ("readme.txt", "folders.txt"):
                        continue
                    got = parse_file(path)
                    if got:
                        found.update(got)
                    self.sources.append({"file": base, "names": len(got)})
        self.names.update(found)
        try:
            with open(self.cache, "w", encoding="utf-8") as f:
                json.dump({str(k): v for k, v in self.names.items()}, f,
                          ensure_ascii=False, indent=0)
        except OSError:
            pass
        return self.names

    def get(self, uid):
        return self.names.get(uid)
