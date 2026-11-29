"""Rose-bot local server. Stdlib only - no Flask, no pip install.

    python server.py            -> http://127.0.0.1:8766
"""

from __future__ import annotations

import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402
import fm26    # noqa: E402
import names as namebook  # noqa: E402
import manager  # noqa: E402
import world  # noqa: E402
import anchors
import tactic_config  # noqa: E402
import tactic  # noqa: E402
import selection
import matchlab
import planning
import history
import career
import sessions
import growth
import scouting
import fm_shortlist
import fm_pool
import fm_staff
import staff
import coaching
import experiment_api

STATIC_ROUTES = frozenset(("/", "/index.html", "/workspace.js", "/workspace.css", "/squad-board.js", "/squad-board.css", "/scouting.js", "/shortlist.js", "/staff.js", "/coaching.js", "/coaching.css", "/filters.js", "/compact.css", "/rosebot.ico", "/experiments.js", "/experiments.css", "/tables.js", "/sessions.js", "/rival.js"))

HERE = os.path.dirname(os.path.abspath(__file__))
# FMSuperScout uses 8765; keep the apps on separate ports.
PORT = int(os.environ.get("ROSE_PORT", "8766"))
MANAGER_NAME = career.NAME
ROSE = engine.Rose()
SCOUTING = scouting.SearchIndex()
FM_POOL = fm_pool.PlayerPool()
FM_STAFF = fm_staff.StaffPool()
GAME_YEAR = 2032          # legacy fallback when no save date is available
NAMES_DIR = os.path.join(HERE, "..", "..", "names")
if career.BILLERICAY:
    NAMES_DIR = str(career.DATA / 'names')
BOOK = namebook.NameBook(os.path.abspath(NAMES_DIR))


def unavailable_in_career(path):
    return career.BILLERICAY and (path.startswith('/api/lab/') or path in {
        '/api/rival', '/api/sessions', '/api/staff/coaching'})


def find_user_manager(ms):
    """Only Martin's No Marty No Party manager is eligible."""
    return career.manager_for(ms)


def own_team(requested=None):
    return career.team_for(ROSE, manager.managers(ROSE), requested)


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


def snapshot_scores(data):
    ranks = world.for_rose(ROSE)
    shape = []
    if isinstance(data, dict):
        if data.get('tactic') is not None:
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
        pos, score = ranks.best(raw, positions)
        foot_issues = {s[0]: reason for s in shape if (reason := selection.raw_foot_issue(raw, s))}
        rows.append({'position': pos, 'meta': score,
                     'potential_meta': ranks.position_score(matchlab.potential_score(raw, pos, item.get('ca'), item.get('pa')), pos),
                     'slot_scores': {s[0]: None if s[0] in foot_issues else ranks.slot_score(selection.tactical_score(raw, s), s)
                                     for s in shape},
                     'slot_foot_issues': foot_issues,
                     'scores': {p: ranks.position_score(matchlab.score(raw, p), p) for p in matchlab.POSITIONS}})
    return {'id': matchlab.PROFILE['id'], 'meta_scale': anchors.SCALE_ID,
            'snapshot': str(ROSE.loaded_at) if ROSE.players else None, 'rows': rows}


def search_players(query, *, shortlist=False):
    members = None
    if ROSE.rosters is not None and query.get('club', '').strip().casefold() == career.CLUB.casefold():
        club = ROSE.u64(own_team() + fm26.OFF_T_CLUB)
        members = ROSE.rosters.club_members(club)
    pool = FM_POOL.resolve(query['pool'], ROSE.loaded_at) if query.get('pool') else None
    return SCOUTING.search(ROSE, query, BOOK.get, shortlist=shortlist, club_members=members,
                           pool=pool)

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
             'age': today.year-p.dob.year-((today.month,today.day)<(p.dob.month,p.dob.day)) if p.dob else None,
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

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        endpoint = urlparse(self.path).path
        if unavailable_in_career(endpoint):
            return self._send({'error': 'This view belongs to the Rangers career.'}, 404)
        if endpoint in ('/api/selection-policy', '/api/snapshot-meta'):
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self._send({'error': 'Same-origin request required.'}, 403)
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 2_000_000:
                    raise ValueError('Invalid request size.')
                data = json.loads(self.rfile.read(length))
                if endpoint == '/api/selection-policy':
                    with ROSE.lock:
                        selection.set_threshold(data['minimum'])
                    return self._send({'minimum': selection.MINIMUM})
                with ROSE.lock:
                    payload = snapshot_scores(data)
                return self._send(payload)
            except (ValueError, TypeError, KeyError, OSError) as exc:
                return self._send({'error': str(exc)}, 400)
        if endpoint in ('/api/players/shortlist', '/api/players/fm-list', '/api/staff/fm-list'):
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self._send({'error': 'Same-origin request required.'}, 403)
            query = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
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
                    if query.pop('snapshot', '') != str(ROSE.loaded_at):
                        return self._send({'error': 'The game data changed. Apply your filters again.'}, 409)
                    ids = search_players(query, shortlist=True)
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
                if career.BILLERICAY and (not isinstance(data, dict) or data.get('id') != 'fm27_billericay' or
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
            if path in STATIC_ROUTES or path in ('/api/app', '/api/status', '/api/sessions', '/api/staff/coaching'):
                return self._get()
            with ROSE.lock:
                return self._get()
        except (ValueError, TypeError, KeyError) as error:
            return self._send({'error': str(error)}, 400)
        except (OSError, RuntimeError) as error:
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
                               potential_meta=ranks.position_score(matchlab.potential_score(raw, pos, row['ca'], row['pa']), pos))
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

        if p == '/api/sessions':
            population=q.get('club', ['rangers'])[0]
            if population in ('world','staff'):
                return self._send(growth.report(population,q.get('selected',[None])[0],q.get('baseline',[None])[0],
                    search=q.get('search',[''])[0],staff_club=q.get('staff_club',[''])[0],
                    sort=q.get('sort',['name'])[0],direction=q.get('direction',['asc'])[0],offset=q.get('offset',[0])[0],change_kind=q.get('kind',[''])[0]))
            return self._send(sessions.report(q.get('selected', [None])[0], q.get('baseline', [None])[0], club=q.get('club', ['rangers'])[0]))

        if p == '/api/app':
            return self._send({'app': 'rosebot', 'port': PORT, 'career': career.PROFILE})

        if p == '/api/staff':
            token = q.get('pool', [None])[0]
            if career.BILLERICAY and not token:
                if not FM_STAFF.token or FM_STAFF.snapshot != ROSE.loaded_at:
                    return self._send({'available': False, 'rows': [], 'total': 0,
                                       'message': 'Filter Staff Recruitment in FM, then load the list with Ctrl+L.'})
                token = FM_STAFF.token
            if token:
                data = FM_STAFF.resolve(token, ROSE.loaded_at)
                return self._send({**staff.query(q, ROSE, data), 'pool': token})
            return self._send(staff.query(q, ROSE))

        if p == '/api/staff/coaching':
            return self._send(coaching.report(q, ROSE.game_date))

        if p == "/api/status":
            return self._send({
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
            a['game_date'] = str(ROSE.today())
            a['profiles'] = selection.PROFILES
            a['research_profile'] = matchlab.PROFILE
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

        if p == "/api/players":
            result = search_players({k: v[0] for k, v in q.items()})
            result['snapshot'] = str(ROSE.loaded_at)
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

        if p.startswith("/api/player/"):
            # Accept a record address (0x...) or a uid. Prefer the address: FM
            # reuses uids, so a uid can match several different players and the
            # drawer would show whichever came first.
            key = p.rsplit("/", 1)[1]
            pl = None
            if key.startswith("key:"):
                matches = [x for x in ROSE.players if selection.player_key(x) == key[4:]]
                if len(matches) > 1:
                    return self._send({"error": "Player identity is ambiguous in this save."}, 409)
                pl = matches[0] if matches else None
            elif key.startswith("0x"):
                try:
                    addr = int(key, 16)
                except ValueError:
                    return self._send({"error": "bad player key"}, 400)
                pl = next((x for x in ROSE.players if x.address == addr), None)
            else:
                try:
                    uid = int(key)
                except ValueError:
                    return self._send({"error": "bad player key"}, 400)
                matches = [x for x in ROSE.players if x.uid == uid]
                if len(matches) > 1:
                    return self._send({"error": "Player UID is ambiguous. Open a specific search result."}, 409)
                pl = matches[0] if matches else None
            if not pl:
                return self._send({"error": "no such player"}, 404)
            role, rscore = engine.best_role(pl)
            # Detail ratings must use the same phases as the selected analysis.
            team_key = (q.get("team") or [""])[0]
            selected = (q.get("tactic") or [""])[0]
            shape = detail_shape(team_key or None, selected)
            ranks = world.for_rose(ROSE)
            research = matchlab.describe(pl.raw, pl.positions, scale_score=ranks.position_score)
            return self._send({
                "uid": pl.uid, "key": selection.player_key(pl), "club": pl.club_label or "Unknown", "name": BOOK.get(pl.uid) or pl.name,
                "full_name": pl.full_name, "common_name": pl.common_name,
                "addr": "0x%x" % pl.address, "ca": pl.ca, "pa": pl.pa,
                "dob": str(pl.dob), "age": (ROSE.today().year - pl.dob.year -
                    ((ROSE.today().month, ROSE.today().day) < (pl.dob.month, pl.dob.day))) if pl.dob else None,
                "height": pl.height_cm, "rep_home": pl.reputation_home,
                "rep_current": pl.reputation_current, "rep_world": pl.reputation_world,
                "rep_expected": int(ROSE.expected_rep(pl.ca)),
                "value": 0 if pl.unattached else (pl.value or None),
                "asking_price": pl.asking_price,
                "wage": pl.wage, "expiry": str(pl.contract_expiry) if pl.contract_expiry else None,
                "positions": pl.positions, "attributes": pl.attributes, "raw": pl.raw,
                "role": role, "role_score": rscore,
                "roles": {r: engine.role_score(pl, r) for r in engine.ROLES},
                "natural_world": ranks.natural_positions(pl),
                "tactical_world": [s for slot in (shape or [])
                                   if (s := ranks.summary(pl, slot))],
                "slot_explanations": [{"slot": slot[0], **ranks.explanation(selection.explain(pl, slot), slot)} for slot in (shape or [])],
                "meta": research['scores'], "meta_scale": anchors.SCALE_ID, "snapshot": str(ROSE.loaded_at),
                "potential_meta": {pos: ranks.position_score(matchlab.potential_score(pl.raw, pos, pl.ca, pl.pa), pos)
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
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nRose-bot stopped.")


if __name__ == "__main__":
    main()
