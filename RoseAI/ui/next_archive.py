"""Dated, career-scoped legend comparisons from the season archive."""
from contextlib import closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys

import season_snapshots

PROJECT = Path(__file__).resolve().parents[2] / 'thenext'
HISTORICAL = PROJECT / 'data/legends.historical.json'
sys.path.insert(0, str(PROJECT / 'src'))
from next_mod.config import Config
from next_mod.engine import build_calibrator, evaluate_player
from next_mod.errors import NextModError


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _setup(db):
    db.execute('''CREATE TABLE IF NOT EXISTS next_runs (
        scope TEXT NOT NULL, snapshot_id INTEGER NOT NULL, model_version TEXT NOT NULL,
        library TEXT NOT NULL, PRIMARY KEY(scope, snapshot_id))''')
    db.execute('''CREATE TABLE IF NOT EXISTS next_results (
        scope TEXT NOT NULL, snapshot_id INTEGER NOT NULL, player_key TEXT NOT NULL,
        result TEXT NOT NULL, PRIMARY KEY(scope, snapshot_id, player_key))''')
    db.execute('''CREATE INDEX IF NOT EXISTS next_player_history
        ON next_results(scope, player_key, snapshot_id)''')
    db.execute('''CREATE TABLE IF NOT EXISTS next_career_legends (
        scope TEXT NOT NULL, player_key TEXT NOT NULL, source_id INTEGER NOT NULL,
        effective_after TEXT NOT NULL, reference TEXT NOT NULL, PRIMARY KEY(scope, player_key))''')


def _career_refs(db, scope, before=None):
    sql = 'SELECT reference, effective_after FROM next_career_legends WHERE scope=?'
    params = [scope]
    if before:
        sql += ' AND effective_after < ?'
        params.append(before)
    return [{**json.loads(ref), 'effective_after': stamp}
            for ref, stamp in db.execute(sql + ' ORDER BY player_key', params)]


def _config():
    config = Config.from_dir(PROJECT / 'config')
    # Every career date uses the same displayed FM scale, independent of cohort size.
    return replace(config, scoring=replace(config.scoring, calibration='full_range'))


def _model(config, career_refs):
    from next_mod.loaders import legends_from_records

    sample = json.loads((PROJECT / 'data/legends.sample.json').read_text(encoding='utf-8-sig'))
    for ref in sample:
        ref['reference_kind'] = 'illustrative'
    historical = json.loads(HISTORICAL.read_text(encoding='utf-8-sig'))
    authentic = historical + career_refs
    known_ids = {ref['id'] for ref in authentic}
    records = authentic + [ref for ref in sample if ref['id'] not in known_ids]
    legends = legends_from_records(records, config).legends if records else []
    # Stamp the scorer, normalization, ingestion, configurations and exact reference data.
    version = hashlib.sha256(b'rosebot-the-next/full-range/v1')
    for source in sorted((PROJECT / 'config').glob('*.json')):
        version.update(source.read_bytes().replace(b'\r\n', b'\n'))
    for name in ('engine', 'models', 'config', 'attributes', 'loaders', 'rosebot'):
        source = PROJECT / 'src/next_mod' / (name + '.py')
        version.update(source.read_bytes().replace(b'\r\n', b'\n'))
    version.update(_json(records).encode())
    library = [{k: v for k, v in ref.items() if k != 'attributes'} for ref in records]
    for summary, legend in zip(library, legends):
        floor = config.scoring.tier_floors[legend.tier] if legend.min_pa is None else legend.min_pa
        summary.update(tier=legend.tier, min_pa=max(floor, config.scoring.min_pa))
    return version.hexdigest()[:16], library, legends


def _driver(contribution):
    return {'attribute': contribution.attribute, 'player': contribution.player_value,
            'legend': contribution.legend_value}


def _result(row, player, evaluation):
    base = {key: row.get(key) for key in ('key', 'uid', 'name', 'club', 'age', 'ca', 'pa')}
    best = evaluation.best if evaluation else None
    runner = evaluation.runner_up if evaluation else None
    drivers = sorted(best.contributions, key=lambda item: -item.support)[:3] if best else []
    difference = max(best.contributions, key=lambda item: item.distance_share, default=None) if best else None
    if evaluation is None:
        status = 'development'
        reason = 'Previously tracked prospect. Youth comparison eligibility has ended.'
    else:
        status = 'headline' if evaluation.strong_match else 'no_match'
        if best and not evaluation.strong_match and evaluation.note != 'no strong comparison':
            status = 'provisional'
        reason = evaluation.note
    return {**base, 'groups': player.groups, 'status': status, 'reason': reason,
            'closest': best.legend_name if best else None, 'legend_id': best.legend_id if best else None,
            'group': best.group if best else None,
            'label': 'The Next ' + best.legend_name if status == 'headline' else None,
            'score': round(best.similarity * 100, 2) if best else None,
            'runner_up': runner.legend_name if runner else None,
            'margin': round(evaluation.margin * 100, 2) if evaluation and evaluation.margin is not None else None,
            'pool_size': best.pool_size if best else 0,
            'credible_pool_size': evaluation.credible_pool_size if evaluation else 0,
            'coverage': round(best.known_weight_pct * 100, 1) if best else None,
            'tier': best.tier if best else None,
            'min_pa': best.min_pa if best else None, 'source': best.source if best else None,
            'reference_kind': best.reference_kind if best else None,
            'drivers': [_driver(item) for item in drivers],
            'difference': _driver(difference) if difference and difference.distance_share > 0 else None}


def _record_run(db, scope, snapshot, config):
    from next_mod.engine import apply_label_cap
    from next_mod.rosebot import players_from_records

    date = snapshot['observed_date']
    version, library, legends = _model(config, _career_refs(db, scope, date))
    rows = [r for r in snapshot['players'] if r.get('prospect') or r.get('club_youth') or r.get('followed')]
    players = players_from_records(rows, config)
    calibrator = build_calibrator(config.scoring, [], legends)
    evaluations = {p.key: evaluate_player(p, legends, config, calibrator) for p in players
                   if p.age is not None and config.scoring.min_age <= p.age <= config.scoring.max_age}
    apply_label_cap(list(evaluations.values()), config.scoring)
    settings = {'legends': library, 'tiers': _tiers(config), 'max_labels_per_legend': config.scoring.max_labels_per_legend}
    db.execute('INSERT INTO next_runs VALUES (?, ?, ?, ?)', (scope, snapshot['id'], version, _json(settings)))
    for row, player in zip(rows, players, strict=True):
        evaluation = evaluations.get(player.key)
        result = _result(row, player, evaluation)
        db.execute('INSERT INTO next_results VALUES (?, ?, ?, ?)',
                   (scope, snapshot['id'], row['key'], _json(result)))


def sync(path, scope):
    """Write each missing observation once. A restart or a library edit cannot rewrite a dated run."""
    if not Path(path).is_file():
        return
    with closing(sqlite3.connect(path, timeout=60)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='season_snapshots' AND type='table'").fetchone():
            return
        with db:
            _setup(db)
        missing = db.execute('''SELECT s.id FROM season_snapshots s WHERE s.scope=?
            AND NOT EXISTS (SELECT 1 FROM next_runs n WHERE n.scope=s.scope AND n.snapshot_id=s.id)
            ORDER BY s.observed_date''', (scope,)).fetchall()
        config = None
        for snapshot_id, in missing:
            with db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('SELECT 1 FROM next_runs WHERE scope=? AND snapshot_id=?',
                              (scope, snapshot_id)).fetchone():
                    continue
                config = config or _config()
                snapshot = season_snapshots.get_snapshot(path, scope, snapshot_id)
                _record_run(db, scope, snapshot, config)


def _tiers(config):
    return dict(config.scoring.tier_floors)


def view(path, scope, snapshot_id=None):
    sync(path, scope)
    archive = season_snapshots.list_snapshots(path, scope)
    if not archive and snapshot_id is None:
        config = _config()
        return {'snapshot': None, 'model_version': None, 'rows': [], 'legends': [], 'tiers': _tiers(config),
                'max_labels_per_legend': config.scoring.max_labels_per_legend}
    snapshot = next((s for s in archive if s['id'] == snapshot_id), None) if snapshot_id is not None else archive[0]
    if snapshot is None:
        raise LookupError('Unknown snapshot in this career.')
    with closing(sqlite3.connect(path, timeout=60)) as db:
        params = (scope, snapshot['id'])
        version, settings_json = db.execute('SELECT model_version, library FROM next_runs WHERE scope=? AND snapshot_id=?',
                                           params).fetchone()
        rows = [json.loads(r[0]) for r in db.execute(
            'SELECT result FROM next_results WHERE scope=? AND snapshot_id=?', params)]
        settings = json.loads(settings_json)
        library = settings['legends']
        seen = {ref['id'] for ref in library}
        library.extend({k: v for k, v in ref.items() if k != 'attributes'}
                       for ref in _career_refs(db, scope) if ref['id'] not in seen)
    order = {'headline': 0, 'provisional': 1, 'no_match': 2, 'development': 3}
    rows.sort(key=lambda r: (order[r['status']], -(r['score'] or 0), r['name'], r['key']))
    return {'snapshot': {'id': snapshot['id'], 'observed_date': snapshot['observed_date']},
            'model_version': version, 'rows': rows, **settings}


def history(path, scope, key):
    if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{24}', key):
        raise ValueError('A valid archived player key is required.')
    sync(path, scope)
    rows = []
    if season_snapshots.list_snapshots(path, scope):
        with closing(sqlite3.connect(path, timeout=60)) as db:
            rows = [{**json.loads(result), 'snapshot_id': ident, 'date': date, 'model_version': model}
                    for ident, date, model, result in db.execute('''
                    SELECT r.snapshot_id, s.observed_date, n.model_version, r.result FROM next_results r
                    JOIN next_runs n USING(scope, snapshot_id)
                    JOIN season_snapshots s ON s.scope=r.scope AND s.id=r.snapshot_id
                    WHERE r.scope=? AND r.player_key=? ORDER BY s.observed_date''', (scope, key))]
    return {'key': key, 'history': rows, 'tiers': _tiers(_config())}


def promote(path, scope, data):
    from next_mod.loaders import legends_from_records
    from next_mod.rosebot import players_from_records

    if not isinstance(data, dict) or type(data.get('snapshot_id')) is not int:
        raise ValueError('Choose an archived youth snapshot.')
    config = _config()
    group, tier, key = (data.get(field) for field in ('position_group', 'tier', 'key'))
    if tier not in _tiers(config):
        raise ValueError('Choose a valid legend tier.')
    sync(path, scope)
    snapshot = season_snapshots.get_snapshot(path, scope, data['snapshot_id'])
    if snapshot is None:
        raise LookupError('Unknown snapshot in this career.')
    row = next((r for r in snapshot['players'] if r['key'] == key), None)
    if not row or type(row.get('age')) is not int or not 15 <= row['age'] <= 20:
        raise ValueError('Choose an archived reference aged 15 to 20.')
    player, = players_from_records([row], config)
    if group not in player.groups:
        raise ValueError('Choose an established position in this youth snapshot.')
    weights = config.weights.vector(group, config.namespace.attributes_for_group(group))
    attrs = {name: player.attributes[name] for name in weights if player.attributes.get(name) is not None}
    if sum(weights[k] for k in attrs) < sum(weights.values()) * config.scoring.min_known_weight_pct:
        raise ValueError('This youth snapshot has insufficient known attributes for its position.')
    date = snapshot['observed_date']
    reference = {'id': 'career_' + key, 'name': player.name, 'position_group': group, 'tier': tier,
                 'min_pa': _tiers(config)[tier], 'player_key': key, 'snapshot_age': player.age,
                 'reference_kind': 'career', 'source': f'{scope}, snapshot {snapshot["id"]} on {date}',
                 'era': f'{row.get("club") or "FM27"} · {date}', 'attributes': attrs}
    legends_from_records([reference], config)
    # Serialize with new captures. A designation starts after the newest date already observed.
    with closing(sqlite3.connect(path, timeout=60)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        previous = db.execute('SELECT reference, effective_after FROM next_career_legends WHERE scope=? AND player_key=?',
                              (scope, key)).fetchone()
        if previous is not None:
            if json.loads(previous[0]) != reference:
                raise ValueError('This player already has a designated youth reference in this career.')
            effective_after = previous[1]
        else:
            effective_after = db.execute('SELECT max(observed_date) FROM season_snapshots WHERE scope=?',
                                         (scope,)).fetchone()[0]
            db.execute('INSERT INTO next_career_legends VALUES (?, ?, ?, ?, ?)',
                       (scope, key, snapshot['id'], effective_after, _json(reference)))
    return {'legend': {**reference, 'effective_after': effective_after}}
