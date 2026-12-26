"""Career-scoped, read-only access to the last complete scouting population."""
from dataclasses import fields
import datetime as dt
import gzip
import hashlib
import json
import os
from pathlib import Path
import pickle
import tempfile
import threading

import engine
import fm_pool
import selection
import tactic_config


LEGACY_NAME = 'live_snapshot_2710_2027-01-04.pkl'
LEGACY_SHA256 = '14ad3b5b52ff5d0ccbad98d405c6c8c8d7e124343734c7bff8f549d2ff90a625'
MAPS = {'raw': engine.fm26.ATTRIBUTES + engine.fm26.PERSON_ATTRIBUTES,
        'attributes': engine.fm26.ATTRIBUTES + engine.fm26.PERSON_ATTRIBUTES,
        'positions': engine.fm26.POSITIONS}
SCALARS = [f.name for f in fields(engine.fm26.Player) if f.name not in MAPS]
DATES = ('dob', 'contract_expiry')


class _LegacyReader(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) == ('fm26', 'Player'):
            return engine.fm26.Player
        if (module, name) == ('datetime', 'date'):
            return dt.date
        raise ValueError('Unexpected record in the legacy archive.')


class Population:
    """Matches the fields used by scouting and world rankings. Has no game handle."""
    def __init__(self, meta, players, clubs, own, performance=None, loans=None, managed_budget=None):
        self.meta, self.players, self.clubs, self.own = meta, players, clubs, set(own)
        self.loaded_at = meta['stamp']
        self.shortlists = fm_pool.PlayerPool(namespace='archive:'+meta['scope'])
        self.game_date = dt.date.fromisoformat(meta['date'])
        self.role_performance = performance
        self.managed_budget = managed_budget
        self.loan_directions = {int(a): direction for a,direction in loans.items()} if loans is not None else None
        self.by_address = {p.address: p for p in players}
        self.by_key = {}
        for p in players:
            key = selection.player_key(p)
            self.by_key[key] = None if key in self.by_key else p
        engine.Rose._fit_market(self)

    expected_rep = engine.Rose.expected_rep

    def today(self):
        return self.game_date

    def directory(self):
        return self.clubs

    def exportable_uids(self, uids):
        """An FMF carries only a UID; exclude any that label multiple retained players."""
        counts = dict.fromkeys((uid for uid in uids if 0 < uid < 0xffffffff), 0)
        for p in self.players:
            if p.uid in counts:
                counts[p.uid] += 1
        safe = [uid for uid in uids if counts.get(uid, 0) <= 1]
        return safe, len(uids) - len(safe)

    def member_addresses(self, uid):
        if self.clubs and str(uid) in self.clubs['members']:
            return set(self.clubs['members'][str(uid)])
        if int(uid) == self.meta['club_uid']:
            return self.own
        raise ValueError('This archive has no verified roster for that club.')

    def recover_club_names(self):
        """Older full directories recorded roster IDs and team pointers separately."""
        names = {str(row['uid']):row.get('name') for row in self.clubs['rows']}
        team_clubs = {}
        for uid, addresses in self.clubs['members'].items():
            if not names.get(uid) or names[uid] == f'Club {uid}':
                continue
            for address in addresses:
                player = self.by_address.get(address)
                # Establish the team's identity using a roster member who also
                # holds a contract with that exact playing team. A loanee's
                # employer or a player listed by both clubs cannot establish it.
                if player and player.team_addr and player.team_addr == player.contract_team_addr:
                    prior = team_clubs.setdefault(player.team_addr,uid)
                    if prior != uid:
                        team_clubs[player.team_addr] = None
        for player in self.players:
            player.playing_club_name = names.get(team_clubs.get(player.team_addr))


def _encode(p):
    scalars = [getattr(p,k) for k in SCALARS]
    return [*scalars, *[[getattr(p,k).get(a) for a in names] for k,names in MAPS.items()]]


def _decode(row, schema):
    keys, maps = schema['fields'], schema['maps']
    if len(row) != len(keys) + len(maps):
        raise ValueError('Invalid archived player record.')
    record = dict(zip(keys, row))
    for k in DATES:
        if record.get(k):
            record[k] = dt.date.fromisoformat(record[k])
    for i, (k, names) in enumerate(maps.items(), len(keys)):
        record[k] = {a:v for a,v in zip(names, row[i], strict=True) if v is not None}
    return engine.fm26.Player(**record)


class Archive:
    def __init__(self, root, scope, club_uid, default_tactic):
        self.root, self.scope, self.club_uid = Path(root), scope, club_uid
        self.default_tactic = default_tactic
        self.path = self.root / 'player-search-v1.jsonl.gz'
        self.lock = threading.RLock()
        self.cached = None
        self.read_version = None
        self.queued = None
        self.worker = None
        self.writing = None
        self.error = None

    def _source(self):
        if self.path.is_file():
            return self.path
        legacy = self.root / LEGACY_NAME
        if self.club_uid == 1570 and self.scope == 'FM27:1570:No Marty No Party' and legacy.is_file():
            return legacy
        return None

    def _legacy_meta(self, stamp):
        document = json.loads((tactic_config.DIRECTORY / (self.default_tactic.removeprefix('config:') + '.json')).read_text('utf-8'))
        if document['applies_to'] != {'game':'FM27', 'club_uid':self.club_uid}:
            raise ValueError('The configured tactic does not match this career.')
        shape = tactic_config.validate(document)
        return dict(scope=self.scope, club_uid=self.club_uid, date='2027-01-04', count=158897,
                    build='FM27 27.1.0+2505117', stamp=stamp, source='Rangers validation scan',
                    tactic=dict(tactic_index=self.default_tactic, tactic_document=document, analysis_shape=shape,
                                shape=[dict(slot=s[0],in_poss=s[1],meta_role=selection.role_profile(s)) for s in shape]))

    def metadata(self):
        path = self._source()
        if path is None:
            return None
        if path != self.path:
            return self._legacy_meta(path.stat().st_mtime)
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            return self._validate(json.loads(stream.readline())['meta'])

    def _validate(self, meta):
        if meta.get('scope') != self.scope or meta.get('club_uid') != self.club_uid:
            raise ValueError('The saved player archive belongs to a different career.')
        return meta

    def read(self, expected=None):
        with self.lock:
            path = self._source()
            if path is None:
                raise ValueError('No player scan saved for this career.')
            version = (path, path.stat().st_mtime_ns)
            if version != self.read_version:
                performance = loans = None
                if path == self.path:
                    with gzip.open(path, 'rt', encoding='utf-8') as stream:
                        header = json.loads(stream.readline())
                        meta = self._validate(header['meta'])
                        groups = json.loads(stream.readline())
                        players = [_decode(json.loads(line), header) for line in stream]
                    clubs, own = groups['clubs'], groups['own']
                    performance = groups.get('role_performance')
                    loans = groups.get('loan_directions')
                    managed_budget = groups.get('managed_budget')
                else:
                    meta = self._legacy_meta(path.stat().st_mtime)
                    with path.open('rb') as stream:
                        if hashlib.file_digest(stream, 'sha256').hexdigest() != LEGACY_SHA256:
                            raise ValueError('The legacy scan failed its recorded fingerprint.')
                        stream.seek(0)
                        snapshot = _LegacyReader(stream).load()
                    players, clubs = snapshot['players'], None
                    managed_budget = snapshot.get('finance')
                    if (str(snapshot['date']) != meta['date'] or snapshot['manager']['club'] != 'Ranger' or
                            not snapshot['manager']['name'].startswith('No Marty No Party')):
                        raise ValueError('The legacy scan does not match this career.')
                    own = [p.address for p in players if p.team_addr in snapshot['clubteams']]
                    for player in players:
                        if player.team_addr in snapshot['clubteams']:
                            player.playing_club_name = 'Rangers FC'
                if meta['count'] != len(players):
                    raise ValueError('Incomplete player archive.')
                self.cached = Population(meta, players, clubs, own, performance, loans, managed_budget)
                if path == self.path and clubs and 'playing_club_name' not in header['fields']:
                    self.cached.recover_club_names()
                self.read_version = version
            if expected is not None and str(expected) != str(self.cached.loaded_at):
                raise ValueError('The archived scan changed. Reload Player Search.')
            return self.cached

    def schedule(self, rose, analysis, clubs=None):
        """Publish once per full sweep, coalescing pending writes after faster consecutive reads."""
        stamp = rose.loaded_at
        if not stamp or stamp != rose.attached_at or not rose.game_date:
            return
        with self.lock:
            if stamp == self.writing or self.queued and self.queued[0]['stamp'] == stamp:
                return
            try:
                previous = self.metadata()
            except (OSError, EOFError, ValueError, KeyError):
                previous = None
            if previous and previous['stamp'] == stamp:
                return
            tactic = {k:analysis[k] for k in ('tactic_index','tactic_document','analysis_shape')}
            tactic['shape'] = [dict(slot=s['slot'], in_poss=s['in_poss'], meta_role=s.get('meta_role'),
                                    choices=[{k:p[k] for k in ('key','name')} if p else None for p in s['choices'][:2]])
                               for s in analysis['shape']]
            meta = dict(scope=self.scope, club_uid=self.club_uid, count=len(rose.players), stamp=stamp,
                        date=str(rose.game_date), build=rose.build.name, source='Rosebot full scan', tactic=tactic)
            try:
                directory = clubs() if clubs is not None else None
            except (ValueError, OSError):
                directory = None
            groups = dict(own=[int(p['addr'],16) for p in analysis['club_squad']], clubs=directory,
                          role_performance=analysis.get('role_performance'), managed_budget=analysis.get('budget'))
            if getattr(rose, 'rosters', None) is not None:
                groups['loan_directions'] = {int(p['addr'],16): p['loan_direction'] for p in analysis['club_squad']
                                             if p.get('loan_direction') in ('in', 'out')}
            meta['has_loan_directions'] = 'loan_directions' in groups
            meta['has_nationalities'] = any(p.nationality_code for p in rose.players)
            self.queued = (meta, groups, rose.players)
            if self.worker is None:
                self.worker = threading.Thread(target=self._drain, name='player-archive', daemon=True)
                self.worker.start()

    def _drain(self):
        while True:
            with self.lock:
                if self.queued is None:
                    self.worker = None
                    self.writing = None
                    return
                meta, groups, players = self.queued
                self.queued, self.writing = None, meta['stamp']
            try:
                self._write(meta, groups, players)
                self.error = None
            except (OSError, ValueError, TypeError) as exc:
                self.error = str(exc)

    def _write(self, meta, groups, players):
        self.root.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.root, prefix='.player-scan-', suffix='.tmp')
        os.close(fd)
        encoder = json.JSONEncoder(separators=(',', ':'), ensure_ascii=False, default=dt.date.isoformat)
        try:
            with gzip.open(tmp, 'wt', encoding='utf-8', compresslevel=1) as stream:
                for item in (dict(meta=meta, fields=SCALARS, maps=MAPS), groups):
                    stream.write(encoder.encode(item) + '\n')
                for player in players:
                    stream.write(encoder.encode(_encode(player)) + '\n')
            with self.lock:
                os.replace(tmp, self.path)
                self.cached = self.read_version = None
        finally:
            Path(tmp).unlink(missing_ok=True)
