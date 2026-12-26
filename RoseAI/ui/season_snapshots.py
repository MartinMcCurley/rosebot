"""Career-scoped player and staff archives at observed January and June boundaries."""
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import zlib


_METADATA = 'id, scheduled_date, observed_date, kind, player_count, staff_count, coverage'
_TABLE = """
    CREATE TABLE IF NOT EXISTS season_snapshots (
        id INTEGER PRIMARY KEY,
        scope TEXT NOT NULL,
        scheduled_date TEXT,
        observed_date TEXT NOT NULL,
        kind TEXT NOT NULL,
        player_count INTEGER NOT NULL,
        staff_count INTEGER NOT NULL,
        coverage TEXT NOT NULL,
        payload BLOB NOT NULL,
        UNIQUE (scope, scheduled_date),
        UNIQUE (scope, observed_date)
    )
"""


def _date(value):
    if type(value) is date:
        return value
    if isinstance(value, str):
        parsed = date.fromisoformat(value)
        if value == parsed.isoformat():
            return parsed
    raise ValueError('The observed game date must be a validated date in YYYY-MM-DD format.')


def _metadata(row):
    result = {key: row[key] for key in _METADATA.split(', ')}
    result['coverage'] = json.loads(result['coverage'])
    return result


def _encode(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get('coverage'), dict):
        raise ValueError('Snapshot coverage must describe the observed populations.')
    for population in ('players', 'staff'):
        rows = payload.get(population)
        if not isinstance(rows, list):
            raise ValueError(f'Snapshot {population} must be a list.')
        seen = set()
        for row in rows:
            key = row.get('key') if isinstance(row, dict) else None
            if not isinstance(key, str) or not key.strip() or key in seen:
                raise ValueError(f'Snapshot {population} must have distinct stable person keys.')
            seen.add(key)
    rows = {kind: payload[kind] for kind in ('players', 'staff')}
    return zlib.compress(json.dumps(rows, separators=(',', ':'), allow_nan=False).encode(), 3)


def _recover_staff(db, snapshot, payload_factory):
    """Supplement an incomplete same-date capture using only its verified staff source."""
    retry = payload_factory()
    staff_coverage = retry['coverage']['staff']
    if (staff_coverage.get('status') != 'available' or
            staff_coverage.get('date') != snapshot['observed_date']):
        return {'status': 'staff_pending', 'snapshot': snapshot}
    row = db.execute('SELECT payload FROM season_snapshots WHERE id=?', (snapshot['id'],)).fetchone()
    populations = json.loads(zlib.decompress(row['payload']))
    populations['staff'] = retry['staff']
    coverage = {**snapshot['coverage'], 'staff': staff_coverage}
    blob = _encode({**populations, 'coverage': coverage})
    count = len(populations['staff'])
    db.execute('UPDATE season_snapshots SET payload=?, coverage=?, staff_count=? WHERE id=?',
               (blob, json.dumps(coverage, allow_nan=False), count, snapshot['id']))
    return {'status': 'staff_recovered', 'snapshot': {**snapshot, 'staff_count': count, 'coverage': coverage}}


def _tracked_prospects(db, scope):
    """Index past youth cohorts once, including archives created before tracking."""
    db.execute("""CREATE TABLE IF NOT EXISTS prospect_tracking (
        scope TEXT NOT NULL, player_key TEXT NOT NULL, PRIMARY KEY(scope, player_key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS indexed_prospect_snapshots (
        snapshot_id INTEGER PRIMARY KEY)""")
    for row in db.execute('''SELECT id, payload FROM season_snapshots WHERE scope=? AND
            id NOT IN (SELECT snapshot_id FROM indexed_prospect_snapshots)''', (scope,)):
        players = json.loads(zlib.decompress(row['payload']))['players']
        db.executemany('INSERT OR IGNORE INTO prospect_tracking VALUES (?, ?)',
                       ((scope, p['key']) for p in players if p.get('prospect') or p.get('club_youth')))
        db.execute('INSERT INTO indexed_prospect_snapshots VALUES (?)', (row['id'],))
    return {row[0] for row in db.execute('SELECT player_key FROM prospect_tracking WHERE scope=?', (scope,))}


def capture_due(path, scope, observed_date, payload_factory, *, track_prospects=False):
    """Call on a verified game-date observation. Materialize both populations only if due.

    First observation establishes a baseline unless it falls exactly on a boundary.
    A forward jump captures the latest crossed boundary at the actual observed date.
    Unavailable staff can be recovered only on the original observation date.
    """
    observed = _date(observed_date)
    if not isinstance(scope, str) or not scope.strip():
        raise ValueError('A career scope is required for archival.')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=60)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN IMMEDIATE')
        db.execute(_TABLE)
        latest = db.execute(
            f'SELECT {_METADATA} FROM season_snapshots WHERE scope=? ORDER BY observed_date DESC LIMIT 1',
            (scope,),
        ).fetchone()
        scheduled = date(observed.year, 6 if observed.month >= 6 else 1, 1)
        if latest:
            last_date = date.fromisoformat(latest['observed_date'])
            if scheduled <= last_date:
                snapshot = _metadata(latest)
                if observed == last_date and snapshot['coverage'].get('staff', {}).get('status') == 'unavailable':
                    factory = (lambda: payload_factory(set())) if track_prospects else payload_factory
                    return _recover_staff(db, snapshot, factory)
                status = 'older_save' if observed < last_date else 'not_due'
                return {'status': status, 'snapshot': snapshot}
        elif observed != scheduled:
            scheduled = None
        payload = payload_factory(_tracked_prospects(db, scope)) if track_prospects else payload_factory()
        archive = _encode(payload)
        staff_coverage = payload['coverage'].get('staff', {})
        if staff_coverage.get('status') == 'available' and staff_coverage.get('date') != observed.isoformat():
            raise ValueError('The staff capture must match the observed game date.')
        row_id = db.execute(
            '''INSERT INTO season_snapshots
               (scope, scheduled_date, observed_date, kind, player_count, staff_count, coverage, payload)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (scope, scheduled.isoformat() if scheduled else None, observed.isoformat(),
             'scheduled' if scheduled else 'baseline', len(payload['players']), len(payload['staff']),
             json.dumps(payload['coverage'], allow_nan=False), archive),
        ).lastrowid
        row = db.execute(f'SELECT {_METADATA} FROM season_snapshots WHERE id=?', (row_id,)).fetchone()
        status = 'staff_pending' if staff_coverage.get('status') == 'unavailable' else 'captured'
        return {'status': status, 'snapshot': _metadata(row)}


def _read_rows(path, query, params):
    path = Path(path)
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)) as db:
        db.row_factory = sqlite3.Row
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='season_snapshots'").fetchone():
            return []
        return db.execute(query, params).fetchall()


def list_snapshots(path, scope):
    """List metadata newest first, without loading populations or creating a database."""
    rows = _read_rows(path, f'SELECT {_METADATA} FROM season_snapshots WHERE scope=? ORDER BY observed_date DESC', (scope,))
    return [_metadata(row) for row in rows]


def get_snapshot(path, scope, snapshot_id):
    """Return both populations for one archived capture within its career."""
    rows = _read_rows(path, f'SELECT {_METADATA}, payload FROM season_snapshots WHERE scope=? AND id=?', (scope, snapshot_id))
    if not rows:
        return None
    row = rows[0]
    return {**_metadata(row), **json.loads(zlib.decompress(row['payload']))}
