"""Rose-bot local server. Stdlib only - no Flask, no pip install.

    python server.py            -> http://127.0.0.1:8766
"""

from __future__ import annotations

import json
import datetime as dt
import hashlib
import os
import sqlite3
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402
import fm26    # noqa: E402
import names as namebook  # noqa: E402
import manager  # noqa: E402
import role_live_stats
import world  # noqa: E402
import anchors
import tactic_config  # noqa: E402
import tactic  # noqa: E402
import selection
import matchlab
import development
import development_history
import planning
import offline_players
import performance_pool
import history
import career
import sessions
import season_snapshots
import next_archive
import snapshot_monitor
import snapshot_rankings
import growth
import scouting
import search_csv
import fm_shortlist
import local_graphics
import fm_pool
import fm_staff
import staff
import staff_roles
import coaching
import club_directory
import experiment_api

STATIC_ROUTES = frozenset(("/", "/index.html", "/workspace.js", "/workspace.css", "/squad-board.js", "/squad-board.css", "/tactics-pitch.js",
                           "/role-profiles.js", "/role-comparison.js", "/role-performance.js", "/role-player.js", "/development-history.js", "/local-art.js",
                           "/clubs.js", "/scouting.js", "/scout-conditions.js", "/scout-sort.js", "/performance-pool.js", "/shortlist.js", "/staff.js", "/coaching.js", "/coaching.css", "/filters.js", "/compact.css", "/rosebot.ico", "/experiments.js", "/experiments.css", "/tables.js", "/sessions.js", "/snapshot-history.js", "/the-next.js", "/rival.js"))

HERE = os.path.dirname(os.path.abspath(__file__))
# FMSuperScout uses 8765; keep the apps on separate ports.
PORT = int(os.environ.get("ROSE_PORT", "8766"))
MANAGER_NAME = career.NAME
ROSE = engine.Rose()
SCOUTING = scouting.SearchIndex()
FM_POOL = fm_pool.PlayerPool()
FM_STAFF = fm_staff.StaffPool()
STAFF_FILES = staff.ShortlistFiles()
WINDOW_PREVIEWS = planning.WindowPreviews()
OFFLINE = offline_players.Archive(career.DATA, career.SCOPE, career.CLUB_UID, career.DEFAULT_TACTIC)
OFFLINE_SEARCH = scouting.SearchIndex()
GAME_YEAR = 2032          # legacy fallback when no save date is available
NAMES_DIR = os.path.join(HERE, "..", "..", "names")
if career.BILLERICAY:
    NAMES_DIR = str(career.DATA / 'names')
BOOK = namebook.NameBook(os.path.abspath(NAMES_DIR))
SEASON_ARCHIVE = career.DATA / 'season_snapshots.sqlite3'
CALENDAR = snapshot_monitor.CalendarMonitor(
    ROSE, SEASON_ARCHIVE, career.SCOPE,
    lambda reader: career.team_for(reader, manager.managers(reader)),
    lambda reader, team, tracked: snapshot_rankings.capture(reader, team=team, tracked_keys=tracked),
    engine.Rose, track_prospects=True, archive_comparisons=next_archive.sync,
)


def unavailable_in_career(path):
    return career.BILLERICAY and (path.startswith('/api/lab/') or path in {
        '/api/rival', '/api/sessions', '/api/sessions/role-history', '/api/staff/coaching'})


def find_user_manager(ms):
    """Only Martin's No Marty No Party manager is eligible."""
    return career.manager_for(ms)


def own_team(requested=None):
    return career.team_for(ROSE, manager.managers(ROSE), requested)


def directory_data(source, token=None):
    if token:
        return FM_STAFF.resolve(token, ROSE.loaded_at)
    if source == 'archive' and not career.BILLERICAY:
        return staff.snapshot()
    if source != 'club' or career.BILLERICAY:
        raise ValueError('Choose a staff source or load an FM Staff Recruitment list.')
    if not ROSE.pid or engine.find_fm()[0] != ROSE.pid:
        raise ValueError('Read the game to load current Rangers staff, or select the dated world snapshot.')
    managers = manager.managers(ROSE)
    team = career.team_for(ROSE, managers)
    data = fm_staff.club_staff_roster(ROSE, team, career.manager_for(managers), all_departments=True)
    data['club_source_key'] = (ROSE.pid, ROSE.loaded_at, team)
    return data


def detail_shape(team, selected):
    if team is None:
        return manager.ROSE_SHAPE
    team = int(str(team), 0)
    if selected == 'rose':
        return manager.ROSE_SHAPE
    if str(selected).isdigit():
        saved = next((t for t in tactic.for_team(ROSE, team) if t['index'] == int(selected)), None)
        return tactic.derive_shape(saved) if saved else []
    presets, _ = tactic_config.load_for(ROSE, team)
    if str(selected).startswith('config:'):
        return next((t['shape'] for t in presets if t['index'] == selected), [])
    return presets[0]['shape'] if presets else manager.DEFAULT_SHAPE


def snapshot_scores(data, reader=None):
    reader = ROSE if reader is None else reader
    ranks = world.for_rose(reader)
    shape = []
    if isinstance(data, dict):
        if reader is not ROSE:
            shape = reader.meta['tactic']['analysis_shape']
        elif data.get('tactic') is not None:
            shape = tactic_config.validate(data['tactic'])
        elif data.get('team') and ROSE.players:
            team = own_team(int(str(data['team']), 0))
            shape = detail_shape(team, data['tactic_index']) if data.get('tactic_index') is not None else manager.DEFAULT_SHAPE
        data = data['players']
    if not isinstance(data, list) or len(data) > 500:
        raise ValueError('Expected up to 500 player snapshots.')
    rows = []
    for item in data:
        raw, positions = item['raw'], item['positions']
        if not isinstance(raw, dict) or not isinstance(positions, dict):
            raise ValueError('Invalid snapshot.')
        # Imported snapshots can carry null for unobserved familiarity.
        positions = {key: value for key, value in positions.items() if value is not None}
        player = SimpleNamespace(raw=raw, positions=positions, ca=item.get('ca'), pa=item.get('pa'))
        pos, score = ranks.best(raw, positions)
        foot_issues = {s[0]: reason for s in shape if (reason := selection.raw_foot_issue(raw, s))}
        slot_scores, projections, slot_issues = {}, {}, {}
        for slot in shape:
            sid = slot[0]
            current = slot_scores[sid] = ranks.eligible_slot_score(player, slot)
            if current is None:
                reasons = selection.explain(player, slot)['reasons']
                if reasons:
                    slot_issues[sid] = ' '.join(reasons)
            projections[sid] = ranks.potential_slot_score(player, slot, item.get('age')) if current is not None else None
        rows.append({'position': pos, 'meta': score,
                     'potential_meta': ranks.position_score(matchlab.potential_score(raw, pos, player.ca, player.pa, item.get('age')), pos),
                     'slot_scores': slot_scores, 'slot_potential_scores': projections,
                     'slot_issues': slot_issues, 'slot_foot_issues': foot_issues,
                     'scores': {p: ranks.position_score(matchlab.score(raw, p), p) for p in matchlab.POSITIONS}})
    return {'id': matchlab.PROFILE['id'], 'meta_scale': anchors.SCALE_ID,
            'snapshot': str(reader.loaded_at) if reader.players else None, 'rows': rows}


def search_context(query):
    stamp = str(ROSE.loaded_at)
    if not query.get('slot'):
        return (), stamp
    team = own_team(int(query['team'], 0) if query.get('team') else None)
    tactic_id = query.get('tactic', '')
    if tactic_id and tactic_id != 'rose' and not (tactic_id.isdigit() or tactic_id.startswith('config:')):
        raise ValueError('Choose a tactic available for the current club.')
    shape = detail_shape(team, tactic_id)
    if not shape:
        raise ValueError('The selected tactic is unavailable. Select the current tactic again.')
    policy = json.dumps([selection.MODEL_VERSION, selection.MINIMUM, shape]).encode()
    return shape, f'{stamp}-{hashlib.sha256(policy).hexdigest()[:16]}'


def managed_loans():
    """The current career's verified forward rosters and contract employers."""
    if ROSE.rosters is None:
        return None
    cached = getattr(ROSE, '_scouting_loans', None)
    if cached and cached[0] == ROSE.loaded_at:
        return cached[1]
    try:
        club = ROSE.u64(own_team() + fm26.OFF_T_CLUB)
        members = ROSE.rosters.club_members(club)
    except ValueError:
        return None
    loans = ROSE.rosters.loan_directions(club, (p for p in ROSE.players if p.address in members))
    ROSE._scouting_loans = (ROSE.loaded_at, loans)
    return loans


def search_players(query, *, shortlist=False, shape=(), csv_columns=None):
    members = None
    if query.get('club_uid'):
        directory = club_directory.live(ROSE)
        selected = directory['members'].get(str(int(query['club_uid'])))
        if selected is None:
            raise ValueError('This club ID is unavailable in the current club directory.')
        members = set(selected)
    elif ROSE.rosters is not None and query.get('club', '').strip().casefold() == career.CLUB.casefold():
        club = ROSE.u64(own_team() + fm26.OFF_T_CLUB)
        members = ROSE.rosters.club_members(club)
    pool = FM_POOL.resolve(query['pool'], ROSE.loaded_at) if query.get('pool') else None
    return SCOUTING.search(ROSE, query, BOOK.get, shortlist=shortlist, club_members=members,
                           pool=pool, shape=shape, csv_columns=csv_columns, loans=managed_loans())

def archive_search_inputs(archive, query):
    if query.get('nationality_code') and not archive.meta.get('has_nationalities'):
        raise ValueError('Primary nationalities were not recorded in this scan.')
    if query.get('club_uid'):
        members = archive.member_addresses(int(query['club_uid']))
    elif query.get('club', '').casefold() == career.CLUB.casefold():
        members = archive.member_addresses(career.CLUB_UID)
    else:
        members = None
    pool = archive.shortlists.resolve(query['pool'], archive.loaded_at) if query.get('pool') else None
    shape = archive.meta['tactic']['analysis_shape'] if query.get('slot') else ()
    stamp = str(archive.loaded_at)
    if shape:
        policy = json.dumps([selection.MODEL_VERSION, selection.MINIMUM, shape]).encode()
        stamp += '-' + hashlib.sha256(policy).hexdigest()[:16]
    return stamp, dict(shape=shape, club_members=members, pool=pool, loans=archive.loan_directions)


def followed_players(club_uid):
    if ROSE.rosters is not None:
        club = next((addr for addr in ROSE.rosters.club_teams
                     if int.from_bytes(ROSE.read_at(addr + 12, 4), 'little') == club_uid), None)
        if club is None:
            return []
        members = ROSE.rosters.club_members(club)
        players = (p for p in ROSE.players if p.address in members)
    else:
        teams = set()
        for team in {p.team_addr for p in ROSE.players if p.team_addr}:
            club = ROSE.u64(team + 48)
            if club and int.from_bytes(ROSE.read_at(club + 12, 4), 'little') == club_uid:
                teams.add(team)
        players = (p for p in ROSE.players if p.team_addr in teams)
    today = ROSE.today()
    return [{'key': selection.player_key(p), 'uid': p.uid, 'addr': hex(p.address),
             'name': who({'uid': p.uid, 'name': p.name}), 'club': 'Rangers' if club_uid == 1570 else 'Celtic',
             'age': development.age_on(p.dob, today),
             'ca': p.ca, 'pa': p.pa, 'positions': p.positions, 'attributes': p.raw,
             'wage': p.wage, 'value': p.value,
             'expiry': str(p.contract_expiry) if p.contract_expiry else None}
            for p in players]


def club_rows(limit=400, min_players=16):
    """The clubs the manager dropdown offers, strongest first.

    The list is cut to clubs with 16+ players and the top 400 by best CA, which
    is right for browsing but wrong for the clubs humans actually run: Rose
    Bot's Hornchurch has 12 contracted players in pre-season and ranks about
    997th, so it could never be selected. Every human-managed club is pinned to
    the top of the list whatever its size.
    """
    seen = {}
    for pl in ROSE.players:
        if not pl.team_addr or not pl.club:
            continue
        e = seen.setdefault(pl.team_addr, {"club": pl.club, "n": 0, "ca": 0,
                                           "team": "0x%x" % pl.team_addr,
                                           "comp": "0x%x" % pl.comp_addr})
        e["n"] += 1
        e["ca"] = max(e["ca"], pl.ca)
    rows = [e for e in seen.values() if e["n"] >= min_players]
    rows.sort(key=lambda e: (-e["ca"], e["club"]))
    rows = rows[:limit]

    pinned = []
    try:
        ms = manager.managers(ROSE) if ROSE.pid else []
    except Exception:
        ms = []
    for m in ms:
        if not m["team"]:
            continue
        t = int(m["team"], 16)
        e = seen.get(t) or {"club": m["club"] or "?", "n": 0, "ca": 0,
                            "team": m["team"], "comp": None}
        e["manager"] = m["name"]
        if e in rows:
            rows.remove(e)
        if e not in pinned:
            pinned.append(e)
    return pinned + rows


def who(r):
    """A player's name. Read from memory; the export book is an override."""
    if isinstance(r, dict):
        return BOOK.get(r["uid"]) or r.get("name") or ("uid %d" % r["uid"])
    return BOOK.get(r) or ("uid %d" % r)


def decorate(rows):
    for r in rows:
        # names come from memory now; an export can still override a spelling
        r["name"] = BOOK.get(r["uid"]) or r.get("name")
    return rows


def advice():
    """What Rose-bot has to say. Every number traces to a value read from memory.

    Three separate lists rather than one blended score, because "who can play on
    Saturday" and "who will be worth £60m in four years" are different questions
    and a single ranking answers neither well.
    """
    if not ROSE.players:
        return []
    rows = decorate(ROSE.scored(GAME_YEAR))
    ranks = world.for_rose(ROSE)
    import statistics
    _pk = [r["per_1k"] for r in rows if r["per_1k"] and r["ca"] >= 120]
    NORM = statistics.median(_pk) if _pk else 0.0
    out = [{
        "kind": "hello",
        "title": "Hello, I am Rose-bot.",
        "body": ("I am reading Football Manager's memory directly - %s players, every "
                 "attribute at 1-100 resolution rather than the 1-20 the game shows you, "
                 "plus Current and Potential Ability, weekly wage and contract expiry. "
                 "Names are not stored per player - FM rebuilds them from its nation name "
                 "pools, and names, read straight from the game with no export needed."
                 % f"{len(ROSE.players):,}"),
    }]

    def card(kind, r, title, body):
        m = {"CA": r["ca"], "PA": r["pa"], "Age": r["age"], "Surplus": r["surplus"]}
        if r.get("wage"):
            m["Wage/wk"] = r["wage"]
        return {"kind": kind, "uid": r["uid"], "title": title, "body": body, "metrics": m}

    # --- ready now: good enough to walk into a side, cheaper than he should be
    # age-capped: telling you the world's best 32-year-old is not advice, it is
    # a fact you already have and cannot act on.
    now = sorted([r for r in rows if r["ca"] >= 145 and r["surplus_now"] > 3
                  and r["meta"] is not None and r["meta"] >= 55 and r["age"] <= 29],
                 key=lambda r: -r["surplus_now"])[:4]
    for r in now:
        out.append(card("sign now", r,
            "Sign now: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Ability %d, and %.1f Meta as a %s. His "
            "reputation of %s corresponds to about %.0f ability in Rosebot's "
            "reputation model, a gap of %.0f points. This is a scouting signal; "
            "it does not establish the transfer fee or availability."
            % (r["ca"], ranks.position_score(r["meta"], r["meta_pos"]), r["meta_pos"], f"{r['rep']:,}",
               r["market_ca"], r["surplus_now"])))

    # --- invest: already a real footballer, and years of growth still to come
    inv = sorted([r for r in rows if r["market_known"] and r["age"] <= 22 and r["ca"] >= 120
                  and r["headroom"] >= 15],
                 key=lambda r: -r["surplus"])[:4]
    for r in inv:
        out.append(card("invest", r,
            "Invest: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Already %d ability at %d years old, with %d points of headroom to %d. "
            "Discounting for age and for how rarely a gap that size fully closes, I "
            "project him at about %.0f. Rosebot's reputation model suggests %.0f, "
            "a %.0f-point gap to investigate alongside the actual fee."
            % (r["ca"], r["age"], r["headroom"], r["pa"], r["projected"],
               r["market_ca"], r["surplus"])))

    # --- academy: too raw to judge on ability, so judged on ceiling alone
    aca = sorted([r for r in rows if r["age"] <= 18 and r["pa"] >= 160],
                 key=lambda r: -r["pa"])[:3]
    for r in aca:
        out.append(card("academy", r,
            "Academy punt: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Current ability %d and potential %d at age %d. Check his present "
            "attributes against your squad before deciding whether he can contribute. "
            "Potential is a ceiling, not a promise of development or resale value."
            % (r["ca"], r["pa"], r["age"])))

    # --- expiring: the cheapest way to sign a good player in FM
    # Rank by ability per pound of wage, not raw ability: a 34-year-old on
    # 350k a week is free to sign and ruinous to keep, which is not a bargain.
    exp = sorted([r for r in rows if r["years_left"] is not None
                  and r["years_left"] <= 1.0 and r["ca"] >= 135
                  and r["meta"] is not None and r["meta"] >= 55 and r["age"] <= 30
                  and r["per_1k"] is not None],
                 key=lambda r: -r["per_1k"])[:4]
    for r in exp:
        out.append(card("expiring", r,
            "Contract running down: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Ability %d, %.1f Meta as a %s, on %s a week - "
            "and his deal expires %s, "
            "about %.1f years away. That is %.1f points of ability per thousand a week, "
            "against a median of %.1f for players of real squad quality. Investigate "
            "a deal near expiry in FM: renewal, compensation, signing fees and wage "
            "demands can change the total cost."
            % (r["ca"], ranks.position_score(r["meta"], r["meta_pos"]), r["meta_pos"],
               ("%s" % f"{r['wage']:,}") if r["wage"] else "an unknown wage",
               r["expiry"], r["years_left"], r["per_1k"], NORM)))

    out.append({
        "kind": "caveat",
        "title": "What is fact here, and what is my opinion.",
        "body": ("Fact, read from memory: ability, potential, reputation, age, wage, "
                 "contract expiry, transfer value, and all 54 visible attributes plus "
                 "all 13 hidden ones. Opinion, and worth arguing with: the meta weights. "
                 "They come from the pooled community profiles. The best eligible player in the "
                 "loaded save scores 99 at each position. Potential Meta uses that same benchmark. "
                 "Selection uses the IP position. Familiarity is shown separately. "
                 "It is a model, not an exact copy of Genie Scout or the match engine. "
                 "World ranks cover eligible men's players with readable attributes in this "
                 "loaded save. Each position uses its research profile; "
                 "position familiarity is what prevents unsuitable assignments."),
    })
    return out


def density():
    """2D histogram of CA vs reputation - 124k points cannot be a scatter."""
    rows = ROSE.scored(GAME_YEAR)
    if not rows:
        return {"bins": [], "curve": [], "max": 0}
    NX, NY = 40, 32
    maxrep = 10000.0
    grid = {}
    for r in rows:
        if not 0 < r["rep"] <= 10000:
            continue
        x = min(NX - 1, int(r["ca"] / 200.0 * NX))
        y = min(NY - 1, int(min(r["rep"], maxrep) / maxrep * NY))
        grid[(x, y)] = grid.get((x, y), 0) + 1
    bins = [{"x": x, "y": y, "n": n} for (x, y), n in grid.items()]
    curve = [{"ca": k, "rep": v} for k, v in sorted(ROSE.rep_curve.items())]
    return {"bins": bins, "curve": curve, "max": max(grid.values(), default=0),
            "nx": NX, "ny": NY, "maxrep": maxrep}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200, *, filename=None):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        if filename is not None:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _csv(self, body, date):
        self.send_response(200)
        self.send_header('Content-Type', 'text/csv; charset=utf-8')
        self.send_header('Content-Disposition', f'attachment; filename="Rosebot-players-{date}.csv"')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        endpoint = urlparse(self.path).path
        if unavailable_in_career(endpoint):
            return self._send({'error': 'This view belongs to the Rangers career.'}, 404)
        if endpoint in ('/api/selection-policy', '/api/snapshot-meta', '/api/offline/snapshot-meta', '/api/the-next/legends', '/api/plan/preview'):
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self._send({'error': 'Same-origin request required.'}, 403)
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 2_000_000:
                    raise ValueError('Invalid request size.')
                data = json.loads(self.rfile.read(length))
                if endpoint == '/api/offline/snapshot-meta':
                    if not isinstance(data, dict):
                        raise ValueError('Expected snapshot data.')
                    with OFFLINE.lock:
                        result = snapshot_scores(data, OFFLINE.read(data.get('stamp')))
                    return self._send(result)
                if endpoint == '/api/plan/preview':
                    if not isinstance(data, dict):
                        raise ValueError('Expected a transfer plan.')
                    with ROSE.lock:
                        payload = WINDOW_PREVIEWS.evaluate(data, career.SCOPE, ROSE.loaded_at, ROSE.players)
                    return self._send(payload)
                if endpoint == '/api/the-next/legends':
                    return self._send(next_archive.promote(SEASON_ARCHIVE, career.SCOPE, data))
                if endpoint == '/api/selection-policy':
                    with ROSE.lock:
                        selection.set_threshold(data['minimum'])
                    return self._send({'minimum': selection.MINIMUM})
                with ROSE.lock:
                    payload = snapshot_scores(data)
                return self._send(payload)
            except KeyError as exc:
                return self._send({'error': str(exc)}, 400)
            except LookupError as exc:
                return self._send({'error': str(exc)}, 404)
            except (ValueError, TypeError, OSError, next_archive.NextModError) as exc:
                return self._send({'error': str(exc)}, 400)
            except sqlite3.Error as exc:
                return self._send({'error': str(exc)}, 500)
        if endpoint in ('/api/players/shortlist', '/api/players/import-shortlist', '/api/players/fm-list',
                        '/api/offline/players/import-shortlist', '/api/offline/players/shortlist',
                        '/api/staff/fm-list','/api/staff/import-shortlist','/api/staff/shortlist'):
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self._send({'error': 'Same-origin request required.'}, 403)
            query = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                if endpoint in ('/api/staff/import-shortlist','/api/staff/shortlist'):
                    with ROSE.lock:
                        token=query.get('pool') or (FM_STAFF.token if career.BILLERICAY else None)
                        if career.BILLERICAY and not token:
                            raise ValueError('Load FM Staff Recruitment first.')
                        data=directory_data(query.get('source', 'club'), token)
                        if endpoint.endswith('/import-shortlist'):
                            length=int(self.headers.get('Content-Length',0))
                            if not 0<length<=fm_shortlist.MAX_FILE_BYTES:
                                raise ValueError('Choose an FM27 staff shortlist of up to 4 MB.')
                            _, ids=fm_shortlist.decode(self.rfile.read(length),staff=True)
                            return self._send(STAFF_FILES.load(data,ids))
                        if query.get('file'):
                            data=STAFF_FILES.resolve(query['file'],data)
                        rows=staff.query(parse_qs(urlparse(self.path).query),ROSE,data,export=True)
                        date=data['source'].get('date') or 'undated'
                    return self._send(fm_shortlist.save(rows,date,staff=True))
                archived = endpoint.startswith('/api/offline/')
                if archived and not query.get('stamp'):
                    raise ValueError('Open the dated player scan before using FM shortlists.')
                if endpoint.endswith('/players/import-shortlist'):
                    length = int(self.headers.get('Content-Length', 0))
                    if not 0 < length <= fm_shortlist.MAX_FILE_BYTES:
                        raise ValueError('Choose an FM27 player shortlist of up to 4 MB.')
                    name, ids = fm_shortlist.decode(self.rfile.read(length))
                    if archived:
                        with OFFLINE.lock:
                            archive = OFFLINE.read(query['stamp'])
                            result = archive.shortlists.import_uids(archive, name, ids)
                            return self._send({**result, 'scope':archive.meta['scope'], 'date':str(archive.today())})
                    with ROSE.lock:
                        if not ROSE.players or not ROSE.build or not ROSE.build.name.startswith('FM27'):
                            raise ValueError('Read your FM27 save before matching a shortlist.')
                        return self._send(FM_POOL.import_uids(ROSE, name, ids))
                if archived:
                    with OFFLINE.lock:
                        archive = OFFLINE.read(query['stamp'])
                        stamp, options = archive_search_inputs(archive, query)
                        if query.get('snapshot') != stamp:
                            return self._send({'error':'The saved scan or tactic changed. Apply your filters again.'}, 409)
                        ids = OFFLINE_SEARCH.search(archive, query, BOOK.get, shortlist=True, **options)
                        safe, ambiguous = archive.exportable_uids(ids)
                        if ids and not any(0 < uid < 0xffffffff for uid in safe):
                            raise ValueError('No matches have a unique FM player ID in this scan.')
                        date, scope = archive.today(), archive.meta['scope']
                    result = fm_shortlist.save(safe, date, archive_club=career.CLUB)
                    return self._send({**result, 'matches':len(ids), 'ambiguous':ambiguous, 'date':str(date), 'scope':scope})
                with ROSE.lock:
                    if endpoint.endswith('/fm-list'):
                        if not ROSE.players:
                            raise ValueError('Read your FM27 save in Rosebot first.')
                        if ROSE.build.clock_rva and engine.builds.read_game_date(
                                ROSE.read_at, ROSE.module_base, ROSE.build) != ROSE.game_date:
                            if not ROSE.refresh():
                                raise ValueError(ROSE.error or 'Read the game again.')
                        pool = FM_STAFF if endpoint == '/api/staff/fm-list' else FM_POOL
                        return self._send(pool.load(ROSE, own_team()))
                    if not ROSE.players or not ROSE.build or not ROSE.build.name.startswith('FM27'):
                        raise ValueError('Read an FM27 save before exporting a shortlist.')
                    shape, stamp = search_context(query)
                    if query.pop('snapshot', '') != stamp:
                        return self._send({'error': 'The game data or tactic changed. Apply your filters again.'}, 409)
                    ids = search_players(query, shortlist=True, shape=shape)
                    game_date = ROSE.today()
                return self._send(fm_shortlist.save(ids, game_date))
            except (ValueError, TypeError, OSError, RuntimeError) as error:
                return self._send({'error': str(error)}, 400)
        if urlparse(self.path).path == '/api/sessions':
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self._send({'error': 'Same-origin request required.'}, 403)
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 8192:
                    raise ValueError('Invalid session request size.')
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError('Expected a session request object.')
                with ROSE.lock:
                    own_team()
                    if data.get('action') == 'start':
                        return self._send(sessions.start(data.get('played_on'), data.get('notes', '')))
                    if data.get('action') not in ('capture', 'finish'):
                        raise ValueError('Unknown session action.')
                    if not ROSE.refresh():
                        raise ValueError(ROSE.error or 'Game refresh failed; the session remains open.')
                    own_team()
                    rangers, celtic = followed_players(1570), followed_players(1569)
                    if not celtic:
                        raise ValueError('No Celtic squad found. Both followed clubs are required to save the session.')
                    tracked = growth.tracked_keys()
                    world_players=[]
                    for player in ROSE.players:
                        key=selection.player_key(player)
                        if player.pa>=145 or key in tracked:
                            world_players.append({'key':key,'uid':player.uid,'name':player.name or str(player.uid),
                                'club':player.club or '', 'ca':player.ca,'pa':player.pa,'attributes':player.raw,
                                'positions':player.positions,'wage':player.wage,'expiry':str(player.contract_expiry) if player.contract_expiry else None})
                    world_data={'model_version':matchlab.PROFILE['id'],'date':str(ROSE.game_date),'captured':ROSE.loaded_at,'players':world_players,
                                'tracked_keys':list(tracked | {p['key'] for p in world_players}),
                                'source':'Live world read — PA 145+ and previously tracked players', 'coverage':'PA 145+ world pool'}
                    staff_warning=None
                    try:
                        staff_data=growth.staff_payload(staff.snapshot(), ROSE.loaded_at, growth.tracked_keys('staff'))
                    except (OSError,ValueError,KeyError,TypeError) as error:
                        staff_data=None
                        staff_warning='Staff were not captured: '+str(error)
                    result=sessions.capture(int(data['number']), ROSE.loaded_at,
                        str(ROSE.game_date) if ROSE.game_date else None, rangers,
                        finish=data['action'] == 'finish', notes=data.get('notes'), celtic=celtic, world=world_data, staff=staff_data)
                    result['staff_warning']=staff_warning
                    return self._send(result)
            except (ValueError, TypeError, KeyError, OSError, RuntimeError) as error:
                return self._send({'error': str(error)}, 400)
        if urlparse(self.path).path.startswith('/api/lab/'):
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self._send({'error': 'Same-origin request required.'}, 403)
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 32 * 1024 * 1024:
                    raise ValueError('Experiment request must be 1 byte–32 MB.')
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError('Expected a JSON object.')
                return self._send(experiment_api.post(urlparse(self.path).path, data, ROSE))
            except (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError) as error:
                return self._send({'error': str(error)}, 400)
        if urlparse(self.path).path == "/api/tactic-config":
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers.get("Host", ""):
                return self._send({"error": "Same-origin request required."}, 403)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 32768:
                    raise ValueError("Tactic configuration must be at most 32 KB.")
                data = json.loads(self.rfile.read(length))
                if career.BILLERICAY and (not isinstance(data, dict) or data.get('id') not in
                        ('fm27_billericay', career.DEFAULT_TACTIC.removeprefix('config:')) or
                        data.get('applies_to') != {'game': 'FM27', 'club_uid': career.CLUB_UID}):
                    raise ValueError('Choose the Billericay Town tactic.')
                tactic_config.save(data)
            except (ValueError, OSError) as exc:
                return self._send({"error": str(exc)}, 400)
            return self._send({"ok": True, "index": "config:" + data["id"]})
        if urlparse(self.path).path == "/api/names/reload":
            BOOK.rescan()
            return self._send({"ok": True, "count": len(BOOK.names),
                               "sources": BOOK.sources,
                               "dir": os.path.abspath(NAMES_DIR)})
        if urlparse(self.path).path == "/api/refresh":
            # The cheap update: re-read the records at the addresses the last
            # sweep found, instead of sweeping again. Falls back to a full
            # attach on its own if too many records have gone.
            ok = ROSE.refresh()
            return self._send({"ok": ok, "error": ROSE.error,
                               "refresh": ROSE.last_refresh,
                               "game_date": str(ROSE.game_date) if ROSE.game_date else None,
                               "players": len(ROSE.players)})

        if urlparse(self.path).path == "/api/attach":
            ok = ROSE.attach()
            return self._send({"ok": ok, "error": ROSE.error,
                               "players": len(ROSE.players),
                               "pid": ROSE.pid, "exe": ROSE.exe,
                               "module_base": "0x%x" % ROSE.module_base if ROSE.module_base else None})
        self._send({"error": "not found"}, 404)

    def do_GET(self):
        try:
            if unavailable_in_career(urlparse(self.path).path):
                return self._send({'error': 'This view belongs to the Rangers career.'}, 404)
            if urlparse(self.path).path.startswith('/api/lab/'):
                return self._send(experiment_api.get(urlparse(self.path).path, parse_qs(urlparse(self.path).query)))
            # Readers get one consistent population; status remains available during attach.
            path = urlparse(self.path).path
            if path.startswith('/api/art/'):
                match = local_graphics.ART_ROUTE.fullmatch(path)
                image = local_graphics.installed().image(match[1],int(match[2])) if match else None
                self.send_response(200 if image else 204)
                self.send_header('Content-Type','image/png')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Cache-Control','private, max-age=3600' if image else 'private, max-age=60')
                if image:
                    self.send_header('Content-Length',str(len(image)))
                self.end_headers()
                if image:
                    self.wfile.write(image)
                return
            if path.startswith('/api/offline/'):
                with OFFLINE.lock:
                    return self._get()
            if path in STATIC_ROUTES or path in ('/api/app', '/api/status', '/api/sessions', '/api/sessions/role-history', '/api/season-snapshots', '/api/the-next', '/api/the-next/history'):
                return self._get()
            with ROSE.lock:
                return self._get()
        except (ValueError, TypeError, KeyError, next_archive.NextModError) as error:
            return self._send({'error': str(error)}, 400)
        except LookupError as error:
            return self._send({'error': str(error)}, 404)
        except (OSError, RuntimeError, sqlite3.Error) as error:
            return self._send({'error': 'Could not complete this request: ' + str(error)}, 500)

    def _get(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        p = u.path

        if p in STATIC_ROUTES:
            path = os.path.join(HERE, p.lstrip("/") if p.endswith(('.js', '.css', '.ico')) else "index.html")
            with open(path, "rb") as f:
                body = f.read()
            if p in ('/', '/index.html'):
                profile = {'club': career.CLUB, 'manager': career.NAME, 'id': career.PROFILE,
                           'defaultTactic': career.DEFAULT_TACTIC}
                body = body.replace(b'__ROSE_CAREER_JSON__', json.dumps(profile).encode())
                body = body.replace(b'__ROSE_CLUB__', career.CLUB.encode())
            self.send_response(200)
            self.send_header("Content-Type", "image/x-icon" if p.endswith('.ico') else "text/javascript; charset=utf-8" if p.endswith(".js") else "text/css; charset=utf-8" if p.endswith(".css") else "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)

        if p == '/api/the-next':
            return self._send(next_archive.view(SEASON_ARCHIVE, career.SCOPE, int(q['id'][0]) if 'id' in q else None))
        if p == '/api/the-next/history':
            return self._send(next_archive.history(SEASON_ARCHIVE, career.SCOPE, q.get('key', [''])[0]))
        if p == '/api/season-snapshots':
            if 'id' not in q:
                return self._send({'snapshots': season_snapshots.list_snapshots(SEASON_ARCHIVE, career.SCOPE),
                                   'error': CALENDAR.error})
            snapshot = season_snapshots.get_snapshot(SEASON_ARCHIVE, career.SCOPE, int(q['id'][0]))
            if snapshot is None:
                return self._send({'error': 'Snapshot not found for this career.'}, 404)
            if 'part' not in q:
                return self._send(snapshot)
            prospects = [player for player in snapshot['players'] if player['prospect']]
            part = int(q['part'][0])
            if part < 1 or (part - 1) * 500 >= len(prospects):
                raise ValueError('That prospect shortlist part does not exist.')
            date = snapshot['observed_date']
            return self._send({
                'format': 'rosebot-shortlist', 'version': 1, 'scope': f'{career.NAME}:FM27:{career.CLUB}',
                'exported': dt.datetime.now(dt.timezone.utc).isoformat(),
                'players': [{**player, 'captured': date} for player in prospects[(part - 1) * 500:part * 500]],
            }, filename=f'Rosebot-{career.PROFILE}-prospects-{date}-part-{part}.json')

        if p == '/api/rival':
            own_team()
            ranks = world.for_rose(ROSE)
            def live_rows(club_uid):
                result = []
                for player in followed_players(club_uid):
                    row = sessions.normalise(player)
                    raw = row['attributes']
                    pos, score = ranks.best(raw, row['positions'])
                    row.update(meta_position=pos, meta=score, meta_scale=anchors.SCALE_ID,
                               meta_positions={p: ranks.position_score(v, p) for p, v in row['meta_positions'].items()},
                               potential_meta=ranks.position_score(matchlab.potential_score(
                                   raw, pos, row['ca'], row['pa'], player['age']), pos))
                    result.append(row)
                return result
            rows = live_rows(1569)
            own = live_rows(1570)
            def summary(players):
                scores = sorted((p['meta'] for p in players if p['meta'] is not None), reverse=True)[:11]
                return {'players': len(players), 'top11_meta': sum(scores)/len(scores) if scores else None,
                        'high_potential': sum(p['pa'] is not None and p['pa'] >= 140 for p in players)}
            return self._send({'club': 'Celtic', 'manager': 'Gary', 'game_date': str(ROSE.today()),
                               'captured': ROSE.loaded_at, 'rows': rows, 'celtic': summary(rows), 'rangers': summary(own)})

        if p == '/api/sessions/role-history':
            return self._send(development_history.report(q.get('key', [''])[0],
                q.get('club', ['rangers'])[0], q.get('through', [None])[0],
                weight_source=q.get('weight_source', [None])[0]))

        if p == '/api/sessions':
            population=q.get('club', ['rangers'])[0]
            if population in ('world','staff'):
                return self._send(growth.report(population,q.get('selected',[None])[0],q.get('baseline',[None])[0],
                    search=q.get('search',[''])[0],staff_club=q.get('staff_club',[''])[0],
                    sort=q.get('sort',['name'])[0],direction=q.get('direction',['asc'])[0],offset=q.get('offset',[0])[0],change_kind=q.get('kind',[''])[0]))
            return self._send(sessions.report(q.get('selected', [None])[0], q.get('baseline', [None])[0], club=q.get('club', ['rangers'])[0]))

        if p == '/api/app':
            return self._send({'app': 'rosebot', 'port': PORT, 'career': career.PROFILE})

        if p == '/api/staff/coach-preview':
            role = q.get('role', [''])[0]
            if role not in staff_roles.CATEGORIES:
                raise ValueError('Choose a coaching assignment.')
            attrs = json.loads(q.get('attributes', ['{}'])[0])
            human = q.get('human') == ['1']
            fields = set(staff_roles.CATEGORIES[role][1] | staff_roles.MENTAL)
            if role == 'sp' and human:
                fields.add('Tactical')
            if not isinstance(attrs, dict) or set(attrs) - fields or any(
                    not (type(v) is int and 1 <= v <= 20 or isinstance(v, str) and v in staff_roles.BANDS)
                    for v in attrs.values()):
                raise ValueError('Use a profile band or an attribute from 1 to 20.')
            return self._send({'rating': staff_roles.rating(attrs, role, human=human)})

        if p == '/api/staff':
            token = q.get('pool', [None])[0]
            if career.BILLERICAY and not token:
                if not FM_STAFF.token or FM_STAFF.snapshot != ROSE.loaded_at:
                    return self._send({'available': False, 'rows': [], 'total': 0,
                                       'message': 'Filter Staff Recruitment in FM, then load the list with Ctrl+L.'})
                token = FM_STAFF.token
            file_token = q.get('file', [None])[0]
            data = directory_data(q.get('source', ['club'])[0], token)
            if file_token:
                data = STAFF_FILES.resolve(file_token, data)
            recruitment_pool = FM_STAFF.token if FM_STAFF.snapshot == ROSE.loaded_at else None
            return self._send({**staff.query(q, ROSE, data), 'pool': token, 'recruitment_pool': recruitment_pool})

        if p == '/api/staff/coaching':
            if not ROSE.pid or engine.find_fm()[0] != ROSE.pid:
                return self._send(coaching.report(q))
            managers = manager.managers(ROSE)
            team = career.team_for(ROSE, managers)
            roster = fm_staff.club_staff_roster(ROSE, team, career.manager_for(managers))
            return self._send(coaching.report(q, roster))

        if p == "/api/status":
            try:
                offline = OFFLINE.metadata()
            except (OSError, EOFError, ValueError, KeyError):
                offline = None
            # The in-memory population can outlive FM. This process check
            # does not open the game or read memory.
            connected = bool(ROSE.players and ROSE.pid and engine.find_fm()[0] == ROSE.pid)
            return self._send({
                "offline": offline, "offline_error": OFFLINE.error, "process_available": connected,
                "names_known": sum(1 for x in ROSE.players if x.name),
                "names_dir": os.path.abspath(NAMES_DIR),
                "attached": bool(ROSE.players), "pid": ROSE.pid, "exe": ROSE.exe,
                "players": len(ROSE.players), "error": ROSE.error,
                "player_scope": "men", "population": ROSE.population,
                "module_base": "0x%x" % ROSE.module_base if ROSE.module_base else None,
                "attributes": fm26.ATTRIBUTES, "positions": fm26.POSITIONS,
                "meta_positions": list(matchlab.POSITIONS), "meta_model": matchlab.PROFILE["id"], "meta_scale": anchors.SCALE_ID,
                "person_attributes": fm26.PERSON_ATTRIBUTES, "hidden_attributes": sorted(fm26.HIDDEN),
                "scout_profiles": scouting.recruitment.PROFILES,
                "role_key_attributes": selection.ROLE_ATTRIBUTES,
                "phase": ROSE.phase, "phase_pct": ROSE.phase_pct, "busy": ROSE.busy,
                "game_year": ROSE.game_date.year if ROSE.game_date else None,
                "game_date": str(ROSE.game_date) if ROSE.game_date else None,
                "date_source": ROSE.date_source,
                "game_build": ROSE.build.name if ROSE.build else None,
                "experimental": ROSE.build.experimental if ROSE.build else False,
                "loaded_at": ROSE.loaded_at,
                "attached_at": ROSE.attached_at,
                "last_refresh": ROSE.last_refresh,
            })

        if p == "/api/managers":
            ms = manager.managers(ROSE)
            me = find_user_manager(ms)
            return self._send({"managers": ms, "user_manager": me,
                               "manager_name": MANAGER_NAME, "rose": me})

        if p in ('/api/club-directory', '/api/offline/club-directory'):
            if p.startswith('/api/offline/') or not ROSE.players:
                population = OFFLINE.read(q.get('stamp', [None])[0])
                directory = club_directory.saved(population, career.CLUB_UID, career.CLUB)
            else:
                own_team()
                live = club_directory.live(ROSE)
                directory = {'rows':live['rows'], 'date':live['date'], 'source':'Loaded club rosters'}
            return self._send({**directory,'crests':local_graphics.installed().club_ids(directory['rows'])})

        if p == "/api/clubs":
            try:
                team = own_team()
            except ValueError as error:
                return self._send({'count': 0, 'clubs': [], 'message': str(error)})
            senior = ROSE.rosters.team_players.get(team, ()) if ROSE.rosters else None
            count = (sum(p.address in senior for p in ROSE.players) if senior is not None else
                     sum(p.team_addr == team for p in ROSE.players))
            rows = [{'team': hex(team), 'club': career.CLUB, 'manager': career.NAME, 'n': count}]
            return self._send({"count": len(rows), "clubs": rows})

        if p == "/api/manager":
            t = (q.get("team") or [""])[0]
            if not t:
                return self._send({"error": "team required"}, 400)
            addr = int(t, 16) if t.startswith("0x") else int(t)
            own_team(addr)
            # Active selection is not decoded; configured phases are explicit.
            ti = (q.get("tactic") or [""])[0]
            # Our human manager's club uses the screenshot-supplied tactic.
            try:
                me = find_user_manager(manager.managers(ROSE))
            except Exception:
                me = None
            own = bool(me and me["team"] and int(me["team"], 16) == addr)
            a = manager.analyse(ROSE, addr, GAME_YEAR,
                                tactic_index=(ti if ti == "rose" or ti.startswith("config:") else
                                              int(ti) if ti.isdigit() else None),
                                own_club=own, controls=json.loads(q.get("controls", ["{}"])[0]),
                                model="matchlab")
            if a.get("error"):
                return self._send(a, 404)
            a["instructions"] = manager.instructions(a)
            ranks = world.for_rose(ROSE)
            by_addr = {"0x%x" % x.address: x for x in ROSE.players}
            for row in a["slots"] + a["shape"]:
                pl = by_addr.get(row.get("addr"))
                if pl:
                    row["world"] = ranks.natural(pl)
                    row["tactical_world"] = ranks.summary(pl, next(s for s in a["analysis_shape"] if s[0] == row["slot"]), model=a["model"])
            a['scope'] = career.SCOPE
            a['snapshot_stamp'] = ROSE.loaded_at
            a['plan_context'] = WINDOW_PREVIEWS.register(career.SCOPE, ROSE.loaded_at, ROSE.players, ranks, a)
            try:
                OFFLINE.schedule(ROSE, a, lambda: club_directory.live(ROSE))
            except (OSError, EOFError, ValueError, KeyError) as error:
                OFFLINE.error = str(error)
            a['game_date'] = str(ROSE.today())
            a['profiles'] = selection.PROFILES
            a['research_profile'] = {**matchlab.PROFILE, 'home_12_to_16_pp': matchlab.HOME_12_TO_16}
            a['club'] = career.CLUB
            return self._send(a)

        if p == '/api/plan':
            addr = int(q.get('team', ['0'])[0], 0)
            own_team(addr)
            if not any(p.team_addr == addr for p in ROSE.players):
                raise ValueError('Select a loaded club before evaluating a plan.')
            return self._send(planning.evaluate(json.loads(q.get('entries', ['[]'])[0]), ROSE.finance(addr),
                                               q.get('include_sales', ['false'])[0] == 'true',
                                               float(q.get('reserve', ['0'])[0])))

        if p == "/api/advice":
            return self._send(advice())

        if p == "/api/density":
            return self._send(density())

        if p in ("/api/players", "/api/players/csv"):
            query = {k: v[0] for k, v in q.items()}
            shape, stamp = search_context(query)
            if p.endswith('/csv'):
                if not ROSE.players or query.get('snapshot') != stamp:
                    raise ValueError('The search snapshot changed. Reload the results before exporting.')
                columns = search_csv.columns(query, scouting.ATTRIBUTES)
                return self._csv(search_players(query, shape=shape, csv_columns=columns), ROSE.today())
            result = search_players(query, shape=shape)
            result['snapshot'] = stamp
            ranks = world.for_rose(ROSE)
            by_addr = {x.address: x for x in ROSE.players}
            for row in result['rows']:
                position = row["meta_pos"]
                row["world"] = (ranks.summary(by_addr[row["address"]], world.position_slot(position), tactical=False)
                                if position else None)
                # Preserve the existing recruitment chart's highlighted picks.
                player = by_addr[row['address']]
                known = (all(row[k] is not None for k in ('ca', 'pa', 'age')) and
                         0 < player.reputation_current <= 10000 and len(ROSE._inv) >= 2)
                row['market_known'] = known
                if known:
                    market_ca = ROSE.expected_ca(player.reputation_current)
                    projected = ROSE.project(player.ca, player.pa, row['age'])
                    row.update(rep=player.reputation_current, market_ca=market_ca,
                               projected=projected, surplus=projected-market_ca,
                               role=engine.best_role(player)[0])
            return self._send(result)

        if p in ('/api/players/performance-pool','/api/offline/players/performance-pool'):
            query = {key: values[0] for key, values in q.items()}
            offline = p.startswith('/api/offline/')
            reader = OFFLINE.read(query.get('stamp')) if offline else ROSE
            shape = reader.meta['tactic']['analysis_shape'] if offline else search_context(query)[0]
            slot = next((s for s in shape if s[0] == query.get('slot')), None)
            if not slot:
                raise ValueError('Choose a tactical slot for match output.')
            if query.get('pool'):
                if query.get('club_uid'):
                    raise ValueError('Choose one player list or a club roster.')
                pools = reader.shortlists if offline else FM_POOL
                members = pools.resolve(query['pool'], reader.loaded_at)
                cohort = 'Saved FM shortlist · recorded club match output' if offline else 'Imported FM Player Database list'
            else:
                uid = int(query.get('club_uid') or career.CLUB_UID)
                if offline:
                    if uid != career.CLUB_UID:
                        raise ValueError('Saved match output covers the managed club.')
                    members = reader.member_addresses(uid)
                    cohort = career.CLUB
                else:
                    directory = club_directory.live(reader)
                    addresses = directory['members'].get(str(uid))
                    club = next((row for row in directory['rows'] if row['uid']==uid), None)
                    if addresses is None or not club:
                        raise ValueError('No verified roster for that club.')
                    members = set(addresses)
                    cohort = club['name']
            def recorded(roster):
                return getattr(reader, 'role_performance', None) if offline else role_live_stats.report(reader, roster)
            return self._send(performance_pool.build(reader, members, slot, cohort, recorded, BOOK.get))

        if p in ('/api/offline/players', '/api/offline/players/csv'):
            query = {k:v[0] for k,v in q.items()}
            archive = OFFLINE.read(query.get('stamp'))
            stamp, options = archive_search_inputs(archive, query)
            if p.endswith('/csv'):
                if query.get('snapshot') != stamp:
                    raise ValueError('The saved search snapshot changed. Reload the results before exporting.')
                columns = search_csv.columns(query, scouting.ATTRIBUTES)
                body = OFFLINE_SEARCH.search(archive, query, BOOK.get, csv_columns=columns, **options)
                return self._csv(body, archive.today())
            result = OFFLINE_SEARCH.search(archive, query, BOOK.get, **options)
            result['snapshot'] = str(archive.loaded_at)
            result['csv_snapshot'] = stamp
            ranks = world.for_rose(archive)
            for row in result['rows']:
                position = row['meta_pos']
                row['world'] = (ranks.summary(archive.by_address[row['address']], world.position_slot(position), tactical=False)
                                if position else None)
            return self._send(result)

        if p.startswith(("/api/player/", "/api/offline/player/")):
            offline = p.startswith('/api/offline/')
            reader = OFFLINE.read(q.get('stamp', [None])[0]) if offline else ROSE
            # Accept a record address (0x...) or a uid. Prefer the address: FM
            # reuses uids, so a uid can match several different players and the
            # drawer would show whichever came first.
            key = p.rsplit("/", 1)[1]
            pl = None
            if key.startswith("key:"):
                if offline:
                    matches = [reader.by_key[key[4:]]] if key[4:] in reader.by_key else []
                    if matches == [None]:
                        return self._send({'error': 'Player identity is ambiguous in this scan.'}, 409)
                else:
                    matches = [x for x in reader.players if selection.player_key(x) == key[4:]]
                if len(matches) > 1:
                    return self._send({"error": "Player identity is ambiguous in this save."}, 409)
                pl = matches[0] if matches else None
            elif key.startswith("0x"):
                try:
                    addr = int(key, 16)
                except ValueError:
                    return self._send({"error": "bad player key"}, 400)
                pl = reader.by_address.get(addr) if offline else next((x for x in reader.players if x.address == addr), None)
            else:
                try:
                    uid = int(key)
                except ValueError:
                    return self._send({"error": "bad player key"}, 400)
                matches = [x for x in reader.players if x.uid == uid]
                if len(matches) > 1:
                    return self._send({"error": "Player UID is ambiguous. Open a specific search result."}, 409)
                pl = matches[0] if matches else None
            if not pl:
                return self._send({"error": "no such player"}, 404)
            role, rscore = engine.best_role(pl)
            # Detail ratings must use the same phases as the selected analysis.
            team_key = (q.get("team") or [""])[0]
            selected = (q.get("tactic") or [""])[0]
            shape = reader.meta['tactic']['analysis_shape'] if offline else detail_shape(team_key or None, selected)
            ranks = world.for_rose(reader)
            research = matchlab.describe(pl.raw, pl.positions, scale_score=ranks.position_score)
            age = development.age_on(pl.dob, reader.today())
            if offline:
                saved_stats = reader.role_performance or {}
                player_key = selection.player_key(pl)
                player_stats = (saved_stats.get('players') or {}).get(player_key)
                performance = {**saved_stats, 'source':'Archived Football Manager scan', 'available':bool(player_stats),
                               'players':{player_key:player_stats} if player_stats else {}}
            else:
                performance = role_live_stats.report(reader, [pl])
            return self._send({
                "uid": pl.uid, "key": selection.player_key(pl), "club": pl.club_label or "Unknown", "name": BOOK.get(pl.uid) or pl.name,
                "portrait_uid": local_graphics.installed().portrait_uid(reader,pl.uid)
                    if offline or (reader.build and reader.build.name.startswith('FM27')) else None,
                "full_name": pl.full_name, "common_name": pl.common_name,
                "addr": "0x%x" % pl.address, "ca": pl.ca, "pa": pl.pa,
                "dob": str(pl.dob), "age": age,
                "height": scouting.observed(pl.height_cm,65534), "rep_home": scouting.observed(pl.reputation_home,10000),
                "rep_current": scouting.observed(pl.reputation_current,10000), "rep_world": scouting.observed(pl.reputation_world,10000),
                "stronger_foot": scouting.stronger_foot(pl.raw), "nationality_code": pl.nationality_code,
                "rep_expected": int(reader.expected_rep(pl.ca)),
                "value": 0 if pl.unattached else (pl.value or None),
                "asking_price": pl.asking_price,
                "wage": pl.wage, "expiry": str(pl.contract_expiry) if pl.contract_expiry else None,
                "positions": pl.positions, "attributes": pl.attributes, "raw": pl.raw,
                "role_projections": selection.role_projections(pl, shape or (), age),
                "role_performance": performance,
                "archive_date": str(reader.today()) if offline else None,
                "role": role, "role_score": rscore,
                "roles": {r: engine.role_score(pl, r) for r in engine.ROLES},
                "natural_world": ranks.natural_positions(pl),
                "tactical_world": [s for slot in (shape or [])
                                   if (s := ranks.summary(pl, slot))],
                "slot_explanations": [{"slot": slot[0], **ranks.explanation(selection.explain(pl, slot), slot),
                                       "pitch_potential_meta": ranks.slot_score(selection.potential_fit(pl, slot, age), slot)}
                                      for slot in (shape or [])],
                "meta": research['scores'], "meta_scale": anchors.SCALE_ID, "snapshot": str(reader.loaded_at),
                "potential_meta": {pos: ranks.position_score(matchlab.potential_score(pl.raw, pos, pl.ca, pl.pa, age), pos)
                                   for pos in matchlab.POSITIONS},
                "research": research,
                "person": {a: pl.attributes.get(a) for a in fm26.PERSON_ATTRIBUTES},
                "flags": engine.filter_fails(pl),
                "hidden": sorted(fm26.HIDDEN),
            })

        self._send({"error": "not found"}, 404)


class RoseServer(ThreadingHTTPServer):
    # Several app windows can request their scripts while the game reader is busy.
    request_queue_size = 64


def main():
    srv = RoseServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d/" % PORT
    print("=" * 58)
    print("  Rose-bot is running at %s" % url)
    print("  Leave this window open. Ctrl+C to stop.")
    print("=" * 58)
    if os.environ.get('ROSE_NO_BROWSER') != '1':
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    stop = threading.Event()
    threading.Thread(target=CALENDAR.run, args=(stop,), name='season-snapshots', daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nRose-bot stopped.")
    finally:
        stop.set()
        srv.server_close()


if __name__ == "__main__":
    main()
