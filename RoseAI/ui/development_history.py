"""Role development from retained club observations in the Rangers career."""
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3

import history
import selection


CLUB_UIDS = {'rangers': 1570, 'celtic': 1569}


def report(key, club, through=None, path=None, *, weight_source=None):
    if club not in CLUB_UIDS or not key or len(key) > 128:
        raise ValueError('Choose a tracked club and a stable player key.')
    if through:
        through = date.fromisoformat(through).isoformat()
    latest = {}
    path = Path(path or history.PATH)
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            # Legacy capture scopes include a formula suffix after the model migration.
            # QA careers and observations from other clubs are independent.
            scope = f'FM27:{CLUB_UIDS[club]}:Default career'
            if 'snapshots' in tables:
                sql = 'SELECT rowid, created, data FROM snapshots WHERE scope IN (?, ?)'
                _collect(db, sql, (scope, scope + ':matchlab-13b-gd-v1'), key, through, latest)
            if 'session_snapshots' in tables:
                payload = 'data' if club == 'rangers' else "json_extract(data, '$.celtic')"
                sql = f"SELECT rowid, COALESCE(json_extract({payload}, '$.captured'), captured), {payload} FROM session_snapshots"
                _collect(db, sql, (), key, through, latest)
    published = weight_source == selection.fm_role_weights.SOURCE
    roles = list(selection.fm_role_weights.GROUPS if published else selection.ROLE_ATTRIBUTES)
    observations = []
    for day, (_, raw) in sorted(latest.items()):
        scores = {role: selection.role_score(raw, role, published=published) for role in roles}
        observations.append({'date': day, 'scores': scores})
    return {'club': club, 'roles': roles, 'observations': observations}


def _collect(db, sql, params, key, through, latest):
    # Project one person's raw attributes in SQLite instead of transferring whole squads.
    rows = db.execute(f"""
        WITH captures(id, stamp, payload) AS ({sql})
        SELECT stamp, json_extract(payload, '$.date') AS game_day,
               json_extract(player.value, '$.attributes')
        FROM captures JOIN json_each(payload, '$.players') AS player
        WHERE json_extract(player.value, '$.key') = ?
          AND (? IS NULL OR json_extract(payload, '$.date') <= ?)
        GROUP BY captures.id
        HAVING COUNT(*) = 1
    """, (*params, key, through, through))
    for stamp, day, attributes in rows:
        if day and (day not in latest or stamp >= latest[day][0]):
            raw = json.loads(attributes) if attributes else {}
            latest[day] = stamp, raw if isinstance(raw, dict) else {}
