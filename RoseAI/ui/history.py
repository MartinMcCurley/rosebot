"""Legacy bounded refresh history, retained as evidence for session-baseline migration."""
import json
import sqlite3
import matchlab
from pathlib import Path
import time
from contextlib import closing

PATH = Path(__file__).resolve().parents[2] / '.rosebot' / 'history.sqlite3'


def record(scope, stamp, game_date, players, recommendations, path=None):
    path = Path(path or PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {'model_version': matchlab.PROFILE['id'], 'date': game_date, 'players': players, 'recommendations': recommendations}
    with closing(sqlite3.connect(path, timeout=30)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS snapshots (scope TEXT, stamp TEXT, created REAL, data TEXT, PRIMARY KEY(scope, stamp))')
        db.execute('BEGIN IMMEDIATE')
        db.execute('INSERT OR IGNORE INTO snapshots VALUES (?, ?, ?, ?)', (scope, str(stamp), time.time(), json.dumps(payload)))
        db.execute('DELETE FROM snapshots WHERE scope=? AND stamp NOT IN (SELECT stamp FROM snapshots WHERE scope=? ORDER BY created DESC LIMIT 30)', (scope, scope))
        rows = db.execute('SELECT stamp, created, data FROM snapshots WHERE scope=? ORDER BY created DESC LIMIT 30', (scope,)).fetchall()
    snapshots = [{'stamp': stamp, 'captured': created, **json.loads(data)} for stamp, created, data in rows]
    return {'snapshots': [{'stamp': s['stamp'], 'captured': s['captured'], 'date': s['date']} for s in snapshots],
            **compare(snapshots[0], snapshots[1] if len(snapshots) > 1 else None)}


def compare(current, previous):
    if previous is None:
        return {'baseline': True, 'changes': [], 'new_recommendations': [], 'previous_date': None}
    before = {p['key']: p for p in previous['players']}
    after = {p['key']: p for p in current['players']}
    changes = []
    for key, p in after.items():
        old = before.get(key)
        if old is None:
            changes.append({'name': p['name'], 'key': key, 'kind': 'joined squad', 'changes': {}})
            continue
        fields = {k: {'before': old.get(k), 'after': p.get(k)} for k in ('ca', 'pa', 'value', 'wage', 'expiry') if old.get(k) != p.get(k)}
        pos, prior = matchlab.best(old.get('attributes') or {}, old.get('positions') or {})
        current_meta = matchlab.score(p.get('attributes') or {}, pos) if pos else None
        if prior is not None and current_meta is not None and current_meta != prior:
            fields['meta'] = {'before': prior, 'after': current_meta}
        attributes = {k: {'before': old.get('attributes', {}).get(k), 'after': v} for k, v in p.get('attributes', {}).items() if old.get('attributes', {}).get(k) != v}
        if fields or attributes:
            changes.append({'name': p['name'], 'key': key, 'kind': 'updated', 'changes': fields, 'attributes': attributes})
    changes += [{'name': p['name'], 'key': key, 'kind': 'left squad', 'changes': {}} for key, p in before.items() if key not in after]
    prior = set(previous['recommendations'])
    return {'baseline': False, 'changes': changes, 'previous_date': previous['date'],
            'new_recommendations': [r for r in current['recommendations'] if r not in prior]}
