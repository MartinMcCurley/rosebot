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
import staff_roles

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
DIRECTORY_ATTRIBUTES = (*ATTRS.values(), 'Authority', 'Goalkeeping')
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
    numeric.update({'attr:' + a: 20 for a in DIRECTORY_ATTRIBUTES})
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
            managers = meta.get('managers') or [{'name': meta.get('manager'), 'club': meta.get('myClub')}]
            identities = {(m.get('name'), m.get('club')) for m in managers}
            for row in rows:
                if row['job'] == 'Manager' and (row['name'], row['club']) in identities:
                    row['human'] = True
            _cache = {'rows': rows, 'players': players, 'source': {
                'name': 'FMSuperScout local snapshot', 'date': meta.get('gameDate'),
                'generated': meta.get('generated'), 'game': meta.get('game'),
                'managers': managers,
                'currency': meta.get('currency') or None,
                'note': 'Staff attributes use the 1–20 scale from the dated FMSuperScout export.'}}
            _stamp = stamp
        return _cache


class ShortlistFiles:
    def __init__(self):
        self.files = {}

    def load(self, data, ids):
        import uuid
        wanted = {str(uid) for uid in ids}
        seen = Counter(str(row['id']) for row in data['rows'] if str(row['id']) in wanted)
        rows = [row for row in data['rows'] if seen[str(row['id'])] == 1]
        token = uuid.uuid4().hex
        if len(self.files) >= 8:
            del self.files[next(iter(self.files))]
        self.files[token] = data, {**data,'rows':rows}
        return {'file':token,'count':len(rows),'total':len(ids),'duplicates':len(ids)-len(wanted),
                'missing':len(wanted)-len(seen),'ambiguous':len(seen)-len(rows)}

    def resolve(self, token, data):
        saved = self.files.get(token)
        if saved:
            original, subset = saved
            if original is data:
                return subset
            if data.get('club_source_key') and data['club_source_key'] == original.get('club_source_key'):
                ids = {row['id'] for row in subset['rows']}
                return {**data, 'rows': [row for row in data['rows'] if row['id'] in ids]}
        raise ValueError('Staff source changed. Reopen the .fmf staff shortlist.')


def query(params, rose, data=None, *, export=False):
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
    if team and 'players' in data:
        counts = Counter(data['players'].get(str(p.uid)) for p in rose.players if p.team_addr == team)
        counts.pop(None, None)
        default_club = counts.most_common(1)[0][0] if counts else ''
    club = get('club', default_club or '*')
    needle, job = get('search').casefold().strip(), get('job')
    attribute = get('attribute')
    minimum = float(get('minimum', '0') or 0)
    if attribute and attribute not in DIRECTORY_ATTRIBUTES:
        raise ValueError('Unknown staff attribute.')
    if not 0 <= minimum <= 20:
        raise ValueError('Staff attribute minimum must be between 0 and 20.')
    rows = [r for r in data['rows'] if (club == '*' or (not r['club'] if club == '__free__' else r['club'] == club))
            and (not job or r['job'] == job)
            and (not needle or needle in (r['name'] + ' ' + r['club']).casefold())
            and (not attribute or (r['attributes'].get(attribute) is not None and r['attributes'][attribute] >= minimum))]
    rows = filter_rows(rows, json.loads(get('filters', '{}')), data['source']['date'], default_club)
    role = get('role')
    minimum_stars = float(get('min_stars', '0'))
    if role and role not in staff_roles.CATEGORIES and role not in staff_roles.JOBS:
        raise ValueError('Unknown staff comparison role.')
    if minimum_stars not in [n / 2 for n in range(11)] or minimum_stars and role not in staff_roles.CATEGORIES:
        raise ValueError('Choose a coaching assignment and a half-star minimum from 0 to 5.')
    if role:
        rows = [dict(row, role_rating=staff_roles.rating(row['attributes'], role, human=row.get('human', False))) for row in rows]
        if minimum_stars:
            rows = [r for r in rows if r['role_rating'] and r['role_rating']['low'] >= minimum_stars]
    sort = get('sort', 'name')
    star_role = sort.removeprefix('stars:') if sort.startswith('stars:') else None
    if star_role not in staff_roles.CATEGORIES and not (role and sort == 'role_rating') and sort not in ('name', 'club', 'job', 'age', 'wage', 'ca', 'pa', 'nationality', 'expires') and sort not in DIRECTORY_ATTRIBUTES:
        raise ValueError('Unknown staff sort column.')
    reverse = get('direction', 'desc' if sort not in ('name', 'club', 'job', 'age', 'wage') else 'asc') == 'desc'
    def key(row):
        if sort == 'role_rating' or star_role:
            score = (row['role_rating'] if sort == 'role_rating' or star_role == role
                     else staff_roles.rating(row['attributes'], star_role, human=row.get('human', False)))
            return (score['low'], score['high'], score.get('points_low', 0)) if score else None
        value = row['attributes'].get(sort) if sort in DIRECTORY_ATTRIBUTES else row.get(sort)
        return None if value == '' and sort in ('nationality', 'expires') else value
    # Unknown values stay at the bottom in either direction.
    known, unknown = [], []
    for row in rows:
        value = key(row)
        if value is None:
            unknown.append(row)
        else:
            known.append(((value.casefold() if isinstance(value, str) else value, row['name']), row))
    known.sort(key=lambda entry: entry[0], reverse=reverse)
    rows = [row for _, row in known] + unknown
    if export:
        return [int(row['id']) for row in rows if str(row['id']).isdigit()]
    page = min(page, max(0, (len(rows) - 1) // 100))
    live_date = str(rose.game_date) if rose.game_date else None
    page_rows = [dict(r, stars={k: (r['role_rating'] if k == role else
                                    staff_roles.rating(r['attributes'], k, human=r.get('human', False)))
                               for k in staff_roles.CATEGORIES}) for r in rows[page * 100:(page + 1) * 100]]
    return {'available': True, 'rows': page_rows, 'total': len(rows),
            'population': len(data['rows']), 'page': page, 'page_size': 100, 'roles': staff_roles.options(),
            'clubs': sorted({r['club'] for r in data['rows'] if r['club']}),
            'jobs': sorted({r['job'] for r in data['rows'] if r['job']}), 'attributes': DIRECTORY_ATTRIBUTES,
            'default_club': default_club, 'selected_club': club, 'source': data['source'],
            'live_date': live_date, 'date_mismatch': bool(live_date and live_date != data['source']['date'])}
