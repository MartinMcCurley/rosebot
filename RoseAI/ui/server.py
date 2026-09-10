"""Rose-bot local server. Stdlib only - no Flask, no pip install.

    python server.py            -> http://127.0.0.1:8765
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

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("ROSE_PORT", "8765"))
ROSE = engine.Rose()
GAME_YEAR = 2032          # until the in-game clock is mapped
NAMES_DIR = os.path.join(HERE, "..", "..", "names")
BOOK = namebook.NameBook(os.path.abspath(NAMES_DIR))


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
                  and r["meta"] >= 55 and r["age"] <= 29],
                 key=lambda r: -r["surplus_now"])[:4]
    for r in now:
        out.append(card("sign now", r,
            "Sign now: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Ability %d, and %.0f out of 100 to the match engine as a %s. His "
            "reputation of %s is what the game "
            "gives a player of about %.0f ability, so on the game's own pricing you are "
            "getting roughly %.0f points of player for free."
            % (r["ca"], r["meta"], r["meta_pos"], f"{r['rep']:,}",
               r["market_ca"], r["surplus_now"])))

    # --- invest: already a real footballer, and years of growth still to come
    inv = sorted([r for r in rows if r["age"] <= 22 and r["ca"] >= 120
                  and r["headroom"] >= 15],
                 key=lambda r: -r["surplus"])[:4]
    for r in inv:
        out.append(card("invest", r,
            "Invest: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Already %d ability at %d years old, with %d points of headroom to %d. "
            "Discounting for age and for how rarely a gap that size fully closes, I "
            "project him at about %.0f. The game prices him like a %.0f. That %.0f-point "
            "gap is the buy."
            % (r["ca"], r["age"], r["headroom"], r["pa"], r["projected"],
               r["market_ca"], r["surplus"])))

    # --- academy: too raw to judge on ability, so judged on ceiling alone
    aca = sorted([r for r in rows if r["age"] <= 18 and r["pa"] >= 160],
                 key=lambda r: -r["pa"])[:3]
    for r in aca:
        out.append(card("academy", r,
            "Academy punt: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Only %d ability now, so he cannot help you this season - but a ceiling of "
            "%d. At %d years old that is a lottery ticket worth owning; most will not "
            "get there, and the ones who do cost 60 million later."
            % (r["ca"], r["pa"], r["age"])))

    # --- expiring: the cheapest way to sign a good player in FM
    # Rank by ability per pound of wage, not raw ability: a 34-year-old on
    # 350k a week is free to sign and ruinous to keep, which is not a bargain.
    exp = sorted([r for r in rows if r["years_left"] is not None
                  and r["years_left"] <= 1.0 and r["ca"] >= 135
                  and r["meta"] >= 55 and r["age"] <= 30
                  and r["per_1k"] is not None],
                 key=lambda r: -r["per_1k"])[:4]
    for r in exp:
        out.append(card("expiring", r,
            "Contract running down: %s, %s, age %d" % (who(r), r["pos"], r["age"]),
            "Ability %d, %.0f out of 100 to the match engine as a %s, on %s a week - "
            "and his deal expires %s, "
            "about %.1f years away. That is %.1f points of ability per thousand a week, "
            "against a median of %.1f for players of real squad quality. One this good "
            "normally costs a fee; this one will not. Watching expiry dates needs no "
            "scouting insight at all, which is exactly why it is the cheapest edge in the game."
            % (r["ca"], r["meta"], r["meta_pos"],
               ("%s" % f"{r['wage']:,}") if r["wage"] else "an unknown wage",
               r["expiry"], r["years_left"], r["per_1k"], NORM)))

    out.append({
        "kind": "caveat",
        "title": "What is fact here, and what is my opinion.",
        "body": ("Fact, read from memory: ability, potential, reputation, age, wage, "
                 "contract expiry, transfer value, and all 54 visible attributes plus "
                 "all 13 hidden ones. Opinion, and worth arguing with: the meta weights. "
                 "Those come from FM-Arena's testing rather than from me, but a weight "
                 "table is still a model of the match engine, not the engine itself, and "
                 "the goalkeeper column and the Knap floor are the parts I would question "
                 "first. The other soft spot is price: reputation stands in for a transfer "
                 "fee, and across the squad-quality range a player's reputation sits within "
                 "about 5% of what his ability predicts, so it finds mild bargains rather "
                 "than steals. The real mispricing in FM is age, and reputation barely "
                 "charges for it."),
    })
    return out


def density():
    """2D histogram of CA vs reputation - 124k points cannot be a scatter."""
    rows = ROSE.scored(GAME_YEAR)
    if not rows:
        return {"bins": [], "curve": [], "max": 0}
    NX, NY = 40, 32
    maxrep = 20000.0
    grid = {}
    for r in rows:
        x = min(NX - 1, int(r["ca"] / 200.0 * NX))
        y = min(NY - 1, int(min(r["rep"], maxrep) / maxrep * NY))
        grid[(x, y)] = grid.get((x, y), 0) + 1
    bins = [{"x": x, "y": y, "n": n} for (x, y), n in grid.items()]
    curve = [{"ca": k, "rep": v} for k, v in sorted(ROSE.rep_curve.items())]
    return {"bins": bins, "curve": curve, "max": max(grid.values()),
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
        u = urlparse(self.path)
        q = parse_qs(u.query)
        p = u.path

        if p in ("/", "/index.html"):
            path = os.path.join(HERE, "index.html")
            with open(path, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)

        if p == "/api/status":
            return self._send({
                "names_known": sum(1 for x in ROSE.players if x.name),
                "names_dir": os.path.abspath(NAMES_DIR),
                "attached": bool(ROSE.players), "pid": ROSE.pid, "exe": ROSE.exe,
                "players": len(ROSE.players), "error": ROSE.error,
                "module_base": "0x%x" % ROSE.module_base if ROSE.module_base else None,
                "attributes": fm26.ATTRIBUTES, "positions": fm26.POSITIONS,
                "phase": ROSE.phase, "phase_pct": ROSE.phase_pct, "busy": ROSE.busy,
                "game_year": GAME_YEAR,
                "game_date": str(ROSE.game_date) if ROSE.game_date else None,
                "loaded_at": ROSE.loaded_at,
                "attached_at": ROSE.attached_at,
                "last_refresh": ROSE.last_refresh,
            })

        if p == "/api/managers":
            ms = manager.managers(ROSE)
            rose = next((m for m in ms if "rose" in m["name"].lower()), None)
            return self._send({"managers": ms, "rose": rose})

        if p == "/api/clubs":
            seen = {}
            for pl in ROSE.players:
                if not pl.team_addr or not pl.club:
                    continue
                e = seen.setdefault(pl.team_addr, {"club": pl.club, "n": 0, "ca": 0,
                                                   "team": "0x%x" % pl.team_addr,
                                                   "comp": "0x%x" % pl.comp_addr})
                e["n"] += 1
                e["ca"] = max(e["ca"], pl.ca)
            rows = [e for e in seen.values() if e["n"] >= 16]
            rows.sort(key=lambda e: (-e["ca"], e["club"]))
            return self._send({"count": len(rows), "clubs": rows[:400]})

        if p == "/api/manager":
            t = (q.get("team") or [""])[0]
            if not t:
                return self._send({"error": "team required"}, 400)
            addr = int(t, 16) if t.startswith("0x") else int(t)
            # FM does not record which saved tactic is live, so the client can
            # override the best-fitting guess.
            ti = (q.get("tactic") or [""])[0]
            a = manager.analyse(ROSE, addr, GAME_YEAR,
                                tactic_index=int(ti) if ti.isdigit() else None)
            if a.get("error"):
                return self._send(a, 404)
            a["instructions"] = manager.instructions(a)
            return self._send(a)

        if p == "/api/advice":
            return self._send(advice())

        if p == "/api/density":
            return self._send(density())

        if p == "/api/players":
            rows = decorate(ROSE.scored(GAME_YEAR))
            pos = (q.get("pos") or [""])[0]
            if pos:
                rows = [r for r in rows if pos in r["pos"].split("/")]
            maxage = int((q.get("maxage") or [99])[0])
            rows = [r for r in rows if r["age"] <= maxage]
            minca = int((q.get("minca") or [0])[0])
            rows = [r for r in rows if r["ca"] >= minca]
            term = (q.get("uid") or [""])[0].strip()
            if term:
                low = term.lower()
                rows = [r for r in rows
                        if str(r["uid"]).startswith(term)
                        or (r.get("name") and low in r["name"].lower())
                        or (r.get("full_name") and low in r["full_name"].lower())]
            sort = (q.get("sort") or ["rose"])[0]
            rows.sort(key=lambda r: -r.get(sort, 0) if isinstance(r.get(sort), (int, float)) else 0)
            limit = int((q.get("limit") or [80])[0])
            return self._send({"total": len(rows), "rows": rows[:limit]})

        if p.startswith("/api/player/"):
            # Accept a record address (0x...) or a uid. Prefer the address: FM
            # reuses uids, so a uid can match several different players and the
            # drawer would show whichever came first.
            key = p.rsplit("/", 1)[1]
            pl = None
            if key.startswith("0x"):
                addr = int(key, 16)
                pl = next((x for x in ROSE.players if x.address == addr), None)
            if pl is None:
                try:
                    uid = int(key)
                except ValueError:
                    return self._send({"error": "bad player key"}, 400)
                matches = [x for x in ROSE.players if x.uid == uid]
                pl = matches[0] if matches else None
            if not pl:
                return self._send({"error": "no such player"}, 404)
            role, rscore = engine.best_role(pl)
            return self._send({
                "uid": pl.uid, "name": BOOK.get(pl.uid) or pl.name,
                "full_name": pl.full_name, "common_name": pl.common_name,
                "addr": "0x%x" % pl.address, "ca": pl.ca, "pa": pl.pa,
                "dob": str(pl.dob), "age": GAME_YEAR - pl.dob.year if pl.dob else None,
                "height": pl.height_cm, "rep_home": pl.reputation_home,
                "rep_current": pl.reputation_current, "rep_world": pl.reputation_world,
                "rep_expected": int(ROSE.expected_rep(pl.ca)),
                "value": pl.value or None,
                "wage": pl.wage, "expiry": str(pl.contract_expiry) if pl.contract_expiry else None,
                "positions": pl.positions, "attributes": pl.attributes, "raw": pl.raw,
                "role": role, "role_score": rscore,
                "roles": {r: engine.role_score(pl, r) for r in engine.ROLES},
                "meta": {pos: engine.meta_score(pl, pos)
                         for pos in list(engine.weights.POSITION_WEIGHTS) + ["GK"]},
                "person": {a: pl.attributes.get(a) for a in fm26.PERSON_ATTRIBUTES},
                "flags": engine.filter_fails(pl),
                "hidden": sorted(fm26.HIDDEN),
            })

        self._send({"error": "not found"}, 404)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d/" % PORT
    print("=" * 58)
    print("  Rose-bot is running at %s" % url)
    print("  Leave this window open. Ctrl+C to stop.")
    print("=" * 58)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nRose-bot stopped.")


if __name__ == "__main__":
    main()
