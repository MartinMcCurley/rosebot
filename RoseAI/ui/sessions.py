"""Durable real-world play sessions, independent of disposable refresh history."""
import datetime as dt
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import career
import history
import matchlab

FIRST_DATE = '2026-11-11'


def connect(path=None):
    path = Path(path or history.PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.execute('CREATE TABLE IF NOT EXISTS play_sessions (number INTEGER PRIMARY KEY, played_on TEXT NOT NULL, started REAL, ended REAL, notes TEXT NOT NULL DEFAULT "")')
    db.execute('CREATE TABLE IF NOT EXISTS session_snapshots (session INTEGER NOT NULL, stamp TEXT NOT NULL, captured REAL NOT NULL, data TEXT NOT NULL, PRIMARY KEY(session, stamp))')
    db.execute('INSERT OR IGNORE INTO play_sessions VALUES (1, ?, NULL, 0, ?)',
               (FIRST_DATE, 'Martin — Rangers; Gary — Celtic. First FM27 session.'))
    # Import only a real capture from the confirmed first day and Rangers scope.
    # Older GRF Meta is deliberately recalculated from retained raw attributes.
    if not db.execute('SELECT 1 FROM session_snapshots WHERE session=1').fetchone():
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='snapshots'").fetchone()
        if exists:
            rows = db.execute('SELECT stamp, created, data FROM snapshots WHERE scope=? ORDER BY created DESC',
                              ('FM27:1570:Default career',)).fetchall()
            for stamp, captured, data in rows:
                if dt.datetime.fromtimestamp(captured).date().isoformat() == FIRST_DATE:
                    payload = json.loads(data)
                    if payload.get('players'):
                        payload.setdefault('model_version', 'Historical GRF')
                        payload.update(source='Recorded Rangers snapshot from 11 November 2026', coverage='first team')
                        db.execute('INSERT OR IGNORE INTO session_snapshots VALUES (1, ?, ?, ?)', (stamp, captured, json.dumps(payload)))
                        break
    db.commit()
    return db


def normalise(p):
    """Recompute development on a fixed attribute scale across capture dates."""
    raw = p.get('attributes') or {}
    is_staff=p.get('entity')=='staff'
    pos, meta = (None,None) if is_staff else matchlab.best(raw, p.get('positions') or {})
    ca, pa = p.get('ca'), p.get('pa')
    ca = ca if isinstance(ca, (int, float)) and 1 <= ca <= 200 else None
    pa = pa if isinstance(pa, (int, float)) and 1 <= pa <= 200 else None
    original = p.get('model_version') or p.get('model') or 'Unversioned historical snapshot'
    if original == 'matchlab':
        original = 'matchlab-13b-gd-v1'
    return {**p, 'original_model': original, 'historical_meta': p.get('meta') if meta is None else None,
            'rating_model': matchlab.PROFILE['id'] if meta is not None else original, 'ca': ca, 'pa': pa, 'meta': meta, 'meta_position': pos,
            'meta_positions': {} if is_staff else {pos: matchlab.score(raw, pos) for pos in matchlab.POSITIONS},
            'headroom': max(0, pa-ca) if ca is not None and pa is not None else None,
            'potential_used': 100*ca/pa if ca is not None and pa is not None else None}


def delta(a, b):
    return a-b if a is not None and b is not None else None


def development(current, previous):
    before = {p['key']: normalise({'model_version': previous.get('model_version'), **p}) for p in previous.get('players', [])} if previous else {}
    after = {p['key']: normalise({'model_version': current.get('model_version'), **p}) for p in current.get('players', [])} if current else {}
    rows = []
    for key in dict.fromkeys([*after, *before]):
        p, old = after.get(key), before.get(key)
        row = dict(p or old)
        row['kind'] = ('baseline' if not previous else 'joined squad') if old is None else 'left squad' if p is None else 'updated'
        row['deltas'] = {k: delta(p.get(k), old.get(k)) if p and old else None
                         for k in ('ca', 'pa', 'meta', 'headroom', 'potential_used')}
        # Fix the position to the earlier endpoint to separate development from retraining.
        position = old.get('meta_position') if old else None
        fixed_before = old.get('meta') if old else None
        fixed_after = p['meta_positions'].get(position) if p and position else None
        row.update(comparison_position=position, meta_development=delta(fixed_after, fixed_before),
                   meta_growth_pct=100*(fixed_after-fixed_before)/fixed_before
                   if fixed_before and fixed_after is not None else None)
        row['attribute_changes'] = {k: {'before': old.get('attributes', {}).get(k), 'after': v}
                                    for k, v in p.get('attributes', {}).items()
                                    if old.get('attributes', {}).get(k) != v} if p and old else {}
        row['field_changes'] = {k: {'before': old.get(k), 'after': p.get(k)}
                               for k in ('club','job','wage','expiry') if old.get(k)!=p.get(k)} if p and old else {}
        rows.append(row)
    return rows


def report(selected=None, baseline=None, path=None, club='rangers'):
    if club not in ('rangers', 'celtic'):
        raise ValueError('Choose Rangers or Celtic to follow.')
    with closing(connect(path)) as db:
        records = db.execute('SELECT number, played_on, started, ended, notes FROM play_sessions ORDER BY number').fetchall()
        snapshots = db.execute('SELECT session, stamp, captured, data FROM session_snapshots ORDER BY captured, rowid').fetchall()
    endpoints, counts = {}, {}
    for number, stamp, captured, data in snapshots:
        data = json.loads(data)
        if club == 'celtic':
            data = data.get('celtic')
            if not data:
                continue
        # Existing session tables predate per-capture formula identifiers.
        # Only known RoseBot captures can be dated to a former active model.
        source = data.get('source', '')
        if 'model_version' not in data and source.startswith(('Recorded Rangers snapshot', 'Archived live capture', 'Live Rangers read', 'Live Celtic read')):
            captured_on = dt.datetime.fromtimestamp(data.get('captured', captured)).date()
            data['model_version'] = 'Historical GRF' if captured_on < dt.date(2026, 11, 15) else 'matchlab-13b-gd-v1'
        endpoints[number] = {'stamp': stamp, 'captured': captured, **data}
        counts[number] = counts.get(number, 0) + 1
    selected = int(selected) if selected is not None else records[-1][0]
    numbers = [r[0] for r in records]
    if selected not in numbers:
        raise ValueError('Session not found.')
    baseline = int(baseline) if baseline is not None else next((n for n in reversed(numbers) if n < selected), None)
    if baseline is not None and (baseline not in numbers or baseline >= selected):
        raise ValueError('Compare with an earlier session.')
    items = [{'number': n, 'played_on': day, 'started': start, 'ended': end, 'notes': note,
              'status': 'active' if end is None else 'completed', 'captures': counts.get(n, 0),
              'game_date': endpoints.get(n, {}).get('date'), 'captured': endpoints.get(n, {}).get('captured'),
              'source': endpoints.get(n, {}).get('source'), 'coverage': endpoints.get(n, {}).get('coverage')}
             for n, day, start, end, note in records]
    current, previous = endpoints.get(selected), endpoints.get(baseline)
    rows = development(current, previous) if current else []
    timeline = {n: {p['key']: normalise(p) for p in endpoint['players']}
                for n, endpoint in endpoints.items() if n <= selected}
    for row in rows:
        row['trajectory'] = [{'session': n, 'game_date': endpoint['date'], **{k: p[k] for k in ('ca', 'pa', 'meta', 'headroom')}}
                             for n, endpoint in endpoints.items() if n <= selected
                             for p in [timeline[n].get(row['key'])] if p]
    return {'career': career.NAME, 'club': club, 'sessions': items, 'selected': selected, 'baseline': baseline,
            'active': next((s['number'] for s in items if s['status'] == 'active'), None),
            'next_number': numbers[-1]+1, 'rows': rows, 'model': matchlab.PROFILE['id'], 'meta_scale': 'raw',
            'comparison_available': bool(current and previous),
            'baseline_missing': baseline is not None and previous is None,
            'coverage_changed': bool(current and previous and current.get('coverage') != previous.get('coverage'))}


def start(played_on=None, notes='', path=None):
    day = dt.date.fromisoformat(played_on or dt.date.today().isoformat())
    if day > dt.date.today() or day <= dt.date.fromisoformat(FIRST_DATE):
        raise ValueError('Start sessions on their real play date, after Session 1 and no later than today.')
    if not isinstance(notes, str) or len(notes) > 2000:
        raise ValueError('Session notes must be at most 2,000 characters.')
    with closing(connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM play_sessions WHERE ended IS NULL').fetchone():
            raise ValueError('Finish the active session before starting another.')
        last, last_day = db.execute('SELECT number, played_on FROM play_sessions ORDER BY number DESC LIMIT 1').fetchone()
        if day.isoformat() < last_day:
            raise ValueError('Session dates must be chronological.')
        db.execute('INSERT INTO play_sessions VALUES (?, ?, ?, NULL, ?)', (last+1, day.isoformat(), time.time(), notes))
    return report(path=path)


def capture(number, stamp, game_date, players, finish=False, notes=None, path=None, celtic=None, world=None, staff=None):
    if not players or not game_date:
        raise ValueError('Read a real Rangers squad and game date before saving a session snapshot.')
    if notes is not None and (not isinstance(notes, str) or len(notes) > 2000):
        raise ValueError('Session notes must be at most 2,000 characters.')
    with closing(connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        active = db.execute('SELECT number, started FROM play_sessions WHERE ended IS NULL').fetchone()
        if not active or active[0] != number:
            raise ValueError('This session is no longer active. Reload Sessions.')
        if float(stamp) < active[1]:
            raise ValueError('Update the game read after starting this session.')
        payload = {'model_version': matchlab.PROFILE['id'], 'date': game_date, 'players': players, 'source': 'Live Rangers read', 'coverage': 'all club teams'}
        if celtic:
            payload['celtic'] = {'model_version': matchlab.PROFILE['id'], 'date': game_date, 'players': celtic, 'source': 'Live Celtic read', 'coverage': 'all club teams'}
        db.execute('INSERT OR IGNORE INTO session_snapshots VALUES (?, ?, ?, ?)', (number, str(stamp), float(stamp), json.dumps(payload)))
        if world is not None or staff is not None:
            import growth
            if world is not None:
                growth.save(db, number, 'world', world)
            if staff is not None:
                growth.save(db, number, 'staff', staff)
        if notes is not None:
            db.execute('UPDATE play_sessions SET notes=? WHERE number=?', (notes, number))
        if finish:
            db.execute('UPDATE play_sessions SET ended=? WHERE number=?', (time.time(), number))
    return report(path=path)


def import_celtic_baseline(players, game_date, captured, path=None):
    """Add an independently dated, genuine Celtic capture; never replace Rangers."""
    if not players or dt.datetime.fromtimestamp(captured).date().isoformat() != FIRST_DATE:
        raise ValueError('Celtic baseline must be a real capture from Session 1.')
    with closing(connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT stamp, data FROM session_snapshots WHERE session=1 ORDER BY captured DESC LIMIT 1').fetchone()
        if not row:
            raise ValueError('Restore the Rangers Session 1 baseline first.')
        data = json.loads(row[1])
        if 'celtic' not in data:
            data['celtic'] = {'date': str(game_date), 'captured': captured, 'players': players,
                              'source': 'Archived live capture from 11 November 2026; earlier in Session 1 than Rangers',
                              'coverage': 'all club teams'}
            db.execute('UPDATE session_snapshots SET data=? WHERE session=1 AND stamp=?', (json.dumps(data), row[0]))
