"""Read-only, explicitly dated staff snapshots from the local FMSuperScout export.

Staff offsets are not verified by Rosebot. Never describe these as live readings.
No files in FMSuperScout are modified and its scanner is not invoked.
"""
from collections import Counter
import datetime as dt
import json
import math
import os
from pathlib import Path
import threading

ATTRS = {
    'Aanvallen': 'Attacking', 'Verdedigen': 'Defending', 'Fitheid': 'Fitness',
    'Balbezit': 'Possession', 'Technisch': 'Technical', 'Tactisch': 'Tactical',
    'Standaardsituaties': 'Set pieces', 'Vastberadenheid': 'Determination',
    'Man-management': 'People management', 'Motiveren': 'Motivating',
    'Oordeel_vermogen': 'Judging ability', 'Oordeel_potentie': 'Judging potential',
    'Oordeel_staf': 'Judging staff', 'Onderhandelen': 'Negotiating',
    'Tactische_kennis': 'Tactical knowledge', 'Fysiotherapie': 'Physiotherapy',
    'Sportwetenschap': 'Sports science', 'Data_analyse': 'Data analysis',
    'Jeugd': 'Working with youngsters', 'KV_distributie': 'GK distribution',
    'KV_vangen': 'GK handling', 'KV_reflexen': 'GK shot stopping',
    'Aanpassingsvermogen': 'Adaptability',
}
JOBS = {'(Ver)huurmanager': 'Loan manager', 'Assistent-manager': 'Assistant manager',
        'Hoofd jeugdopleiding': 'Head of youth development', 'Hoofdscout': 'Chief scout',
        'Fysiotherapeut': 'Physiotherapist', 'Hoofd fysiotherapie': 'Head physiotherapist',
        'Sportwetenschapper': 'Sports scientist', 'Keeperstrainer': 'Goalkeeping coach',
        'Fitnesstrainer': 'Fitness coach', 'Conditietrainer': 'Fitness coach',
        'Trainer': 'Coach', 'Directeur': 'Director', 'Voorzitter': 'Chairman',
        'Algemeen directeur': 'Managing director', 'Directeur voetbalzaken': 'Director of football',
        'Technisch directeur': 'Technical director', 'Clubarts': 'Club doctor',
        'Hoofd sportwetenschap': 'Head of sports science', 'Media-analist': 'Media analyst',
        'Prestatie analist': 'Performance analyst', 'Analist rekrutering': 'Recruitment analyst',
        'Hoofd performance analyse': 'Head of performance analysis',
        'Hoofd data-analyse': 'Head of data analysis', 'Data-analist': 'Data analyst',
        'Trainer eerste elftal': 'First-team coach', 'Algemeen manager': 'General manager',
        'Staflid': 'Staff member', 'Eigenaar': 'Owner', 'Arts': 'Doctor',
        'Interim-manager': 'Caretaker manager'}
_lock = threading.Lock()
_cache = None
_stamp = None


def filter_rows(rows, filters, today, default_club):
    """Apply validated bounds to the full snapshot before pagination."""
    if not isinstance(filters, dict):
        raise ValueError('Staff filters must be an object.')
    numeric = {'age': 100, 'ca': 200, 'pa': 200, 'wage': 100000000}
    numeric.update({'attr:' + a: 20 for a in ATTRS.values()})
    allowed = set(numeric) | {'search', 'club', 'job', 'nationality', 'contract'}
    if set(filters) - allowed:
        raise ValueError('Unknown staff filter.')
    checks = []
    for key, limits in filters.items():
        if key not in numeric:
            if not isinstance(limits, str):
                raise ValueError('Staff text filters must be strings.')
            continue
        if not isinstance(limits, dict) or set(limits) - {'min', 'max'}:
            raise ValueError('Staff ranges need min and/or max bounds.')
        low, high = limits.get('min'), limits.get('max')
        for value in (low, high):
            if value is not None and (isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or not 0 <= value <= numeric[key]):
                raise ValueError('Staff range is outside its valid bounds.')
        if low is not None and high is not None and low > high:
            raise ValueError('Minimum must not exceed maximum.')
        if low is not None or high is not None:
            checks.append((key, low, high))
    contract = filters.get('contract', '')
    if contract not in ('', 'expiring', 'contracted'):
        raise ValueError('Unknown staff contract filter.')
    try:
        date = dt.date.fromisoformat(str(today)[:10])
    except (ValueError, TypeError):
        date = None
    def matches(row):
        for key, low, high in checks:
            value = row['attributes'].get(key[5:]) if key.startswith('attr:') else row.get(key)
            if value is None or low is not None and value < low or high is not None and value > high:
                return False
        needle = filters.get('search', '').strip().casefold()
        if needle and needle not in (row['name'] + ' ' + row['club']).casefold():
            return False
        club = filters.get('club', '')
        if club == '__mine__':
            if not default_club or row['club'] != default_club:
                return False
        elif club == '__free__':
            if row['club']:
                return False
        elif club and row['club'] != club:
            return False
        if filters.get('job') and row['job'] != filters['job']:
            return False
        if filters.get('nationality', '').casefold() not in row['nationality'].casefold():
            return False
        if contract:
            try:
                expiry = dt.date.fromisoformat(str(row['expires'])[:10])
            except (ValueError, TypeError):
                return False
            if contract == 'expiring' and (date is None or not 0 <= (expiry - date).days <= 365):
                return False
        return True
    return [row for row in rows if matches(row)]


def bounded(value, low, high):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high else None


def normalise(row):
    attrs = row.get('staffAttrs') or {}
    return {'id': str(row['id']), 'name': str(row.get('name') or 'Unnamed staff'),
            'club': str(row.get('club') or ''), 'job': JOBS.get(row.get('job'), row.get('job') or 'Unknown'),
            'age': bounded(row.get('age'), 14, 100), 'ca': bounded(row.get('ca'), 1, 200),
            'pa': bounded(row.get('pa'), 1, 200), 'wage': bounded(row.get('wage'), 0, 100000000),
            'expires': row.get('expires'), 'nationality': ', '.join(row.get('nat') or []),
            'attributes': {label: bounded(attrs.get(key), 1, 20) for key, label in ATTRS.items()}}


def snapshot():
    global _cache, _stamp
    path = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'FMSuperScout/dump.json'
    with _lock:
        stat = path.stat()
        stamp = (str(path), stat.st_mtime_ns, stat.st_size)
        if stamp != _stamp:
            payload = json.loads(path.read_text(encoding='utf-8-sig'))
            rows = [normalise(r) for r in payload.get('staff', []) if isinstance(r, dict) and r.get('id') is not None]
            if not rows:
                raise ValueError('The FMSuperScout export contains no staff records.')
            players = {str(p['id']): p.get('club') for p in payload.get('players', []) if p.get('id') is not None}
            meta = payload.get('meta', {})
            _cache = {'rows': rows, 'players': players, 'source': {
                'name': 'FMSuperScout local snapshot', 'date': meta.get('gameDate'),
                'generated': meta.get('generated'), 'game': meta.get('game'),
                'currency': meta.get('currency') or None,
                'note': 'Staff are from the local FMSuperScout export, not Rosebot live memory. Refresh data in FMSuperScout, then reload this table. Attributes are exported values on a 1–20 scale; no coaching-star formula is assumed.'}}
            _stamp = stamp
        return _cache


def query(params, rose, data=None):
    if data is None:
        try:
            data = snapshot()
        except (OSError, ValueError, TypeError, KeyError) as error:
            return {'available': False, 'rows': [], 'total': 0,
                    'message': 'Staff snapshot unavailable. Fetch data in FMSuperScout and reload Staff.',
                    'detail': str(error)}
    get = lambda key, default='': (params.get(key) or [default])[0]
    page = max(0, int(get('page', '0')))
    team = int(get('team', '0') or '0', 0)
    default_club = data.get('default_club', '')
    if 'players' in data:
        counts = Counter(data['players'].get(str(p.uid)) for p in rose.players if p.team_addr == team)
        counts.pop(None, None)
        default_club = counts.most_common(1)[0][0] if counts else ''
    club = get('club', default_club or '*')
    needle, job = get('search').casefold().strip(), get('job')
    attribute = get('attribute')
    minimum = float(get('minimum', '0') or 0)
    if attribute and attribute not in ATTRS.values():
        raise ValueError('Unknown staff attribute.')
    if not 0 <= minimum <= 20:
        raise ValueError('Staff attribute minimum must be between 0 and 20.')
    rows = [r for r in data['rows'] if (club == '*' or (not r['club'] if club == '__free__' else r['club'] == club))
            and (not job or r['job'] == job)
            and (not needle or needle in (r['name'] + ' ' + r['club']).casefold())
            and (not attribute or (r['attributes'].get(attribute) is not None and r['attributes'][attribute] >= minimum))]
    rows = filter_rows(rows, json.loads(get('filters', '{}')), data['source']['date'], default_club)
    sort = get('sort', 'name')
    if sort not in ('name', 'club', 'job', 'age', 'wage', 'ca', 'pa') and sort not in ATTRS.values():
        raise ValueError('Unknown staff sort column.')
    reverse = get('direction', 'desc' if sort not in ('name', 'club', 'job', 'age', 'wage') else 'asc') == 'desc'
    key = lambda r: r['attributes'].get(sort) if sort in ATTRS.values() else r.get(sort)
    # Unknown values stay at the bottom in either direction.
    known = [r for r in rows if key(r) is not None]
    unknown = [r for r in rows if key(r) is None]
    known.sort(key=lambda r: (str(key(r)).casefold() if isinstance(key(r), str) else key(r), r['name']), reverse=reverse)
    rows = known + unknown
    page = min(page, max(0, (len(rows) - 1) // 100))
    live_date = str(rose.game_date) if rose.game_date else None
    return {'available': True, 'rows': rows[page * 100:(page + 1) * 100], 'total': len(rows),
            'population': len(data['rows']), 'page': page, 'page_size': 100,
            'clubs': sorted({r['club'] for r in data['rows'] if r['club']}),
            'jobs': sorted({r['job'] for r in data['rows'] if r['job']}), 'attributes': list(ATTRS.values()),
            'default_club': default_club, 'selected_club': club, 'source': data['source'],
            'live_date': live_date, 'date_mismatch': bool(live_date and live_date != data['source']['date'])}
