"""Compressed session endpoints for the high-PA world pool and exported staff."""
import datetime as dt
import hashlib
import json
import zlib
from contextlib import closing

import sessions


def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS growth_endpoints (session INTEGER, kind TEXT, data BLOB, PRIMARY KEY(session, kind))')


def encode(payload):
    return zlib.compress(json.dumps(payload, separators=(',', ':')).encode(), 6)


def decode(blob):
    return json.loads(zlib.decompress(blob))


def save(db, number, kind, payload):
    schema(db)
    db.execute('INSERT OR REPLACE INTO growth_endpoints VALUES (?, ?, ?)', (number, kind, encode(payload)))


def import_reference(kind, payload, number=0, path=None):
    """Explicit archival import; reference zero is never a play session."""
    if kind not in ('world', 'staff') or number not in (0, 1):
        raise ValueError('Invalid reference.')
    if number == 1 and dt.datetime.fromtimestamp(payload['captured']).date().isoformat() != sessions.FIRST_DATE:
        raise ValueError('A Session 1 endpoint must actually have been captured on 11 November.')
    with closing(sessions.connect(path)) as db, db:
        schema(db)
        if not db.execute('SELECT 1 FROM growth_endpoints WHERE session=? AND kind=?', (number, kind)).fetchone():
            save(db, number, kind, payload)


def tracked_keys(kind='world', path=None):
    with closing(sessions.connect(path)) as db, db:
        schema(db)
        row = db.execute('SELECT data FROM growth_endpoints WHERE kind=? ORDER BY session DESC LIMIT 1', (kind,)).fetchone()
    if not row:
        return set()
    data=decode(row[0])
    return set(data.get('tracked_keys', [])) | {p['key'] for p in data['players']}


def staff_payload(snapshot, captured, tracked=None):
    source=snapshot['source']
    if source.get('game') != 'FM27' or not source.get('date') or not source.get('generated'):
        raise ValueError('Staff history requires a dated FM27 export.')
    dt.date.fromisoformat(source['date'])
    dt.datetime.fromisoformat(source['generated'])
    tracked=set(tracked or ())
    people=[{**p, 'key': 'staff:'+p['id'], 'entity': 'staff', 'expiry': p.get('expires')}
            for p in snapshot['rows'] if (p.get('pa') or 0)>=170
            or p.get('club','').casefold() in ('rangers','rangers fc','celtic','celtic fc')
            or 'staff:'+p['id'] in tracked]
    fingerprint=hashlib.sha256(json.dumps({'source':source,'players':people}, sort_keys=True).encode()).hexdigest()
    return {'date':source['date'], 'captured':captured, 'players':people, 'source_id':fingerprint,
            'tracked_keys':list(tracked | {p['key'] for p in people}),
            'generated':source['generated'], 'source':'FMSuperScout staff export (not live memory)',
            'coverage':'PA 170+ staff worldwide, all Rangers/Celtic staff and previously tracked staff; attributes 1–20'}


def report(kind, selected=None, baseline=None, path=None, search='', staff_club='', sort='name', direction='asc', offset=0, change_kind=''):
    if kind not in ('world','staff'):
        raise ValueError('Unknown growth population.')
    if sort not in ('name','club','job','kind','ca','pa','headroom','meta','delta_ca','delta_pa','meta_development','attribute_gains') or direction not in ('asc','desc'):
        raise ValueError('Unknown growth sort.')
    offset=max(0,int(offset))
    with closing(sessions.connect(path)) as db, db:
        schema(db)
        archives={n:blob for n,blob in db.execute('SELECT session,data FROM growth_endpoints WHERE kind=? ORDER BY session', (kind,))}
    # Compressed blobs remain small; decode only the endpoints being compared.
    if selected is None and not any(n>0 for n in archives) and 0 in archives:
        selected=0
    selected=int(selected) if selected is not None else None
    if selected==0 and 0 not in archives:
        raise ValueError('No separate reference exists for this population.')
    base=sessions.report(selected if selected else None, path=path)
    selected=base['selected'] if selected is None else selected
    current=decode(archives[selected]) if selected in archives else None
    if baseline is None:
        baseline=next((n for n in sorted(archives,reverse=True) if n<selected),None)
    else:
        baseline=int(baseline)
        if baseline>=selected or baseline not in [s['number'] for s in base['sessions']]+([0] if 0 in archives else []):
            raise ValueError('Choose an earlier reference.')
    previous=decode(archives[baseline]) if baseline in archives else None
    repeated=bool(current and previous and kind=='staff' and
                  (current.get('source_id')==previous.get('source_id') or current['date']<=previous['date']))
    if current and previous and kind=='staff' and not repeated:
        # Do not silently compare an older export generated after the session.
        repeated=current.get('generated','')<=previous.get('generated','')
    rows=sessions.development(current, None if repeated else previous) if current else []
    population=len(rows)
    if change_kind:
        rows=[p for p in rows if p['kind']==change_kind]
    if search.strip():
        needle=search.strip().casefold()
        rows=[p for p in rows if needle in (p['name']+' '+p.get('club','')+' '+p.get('job','')).casefold()]
    if kind=='staff' and staff_club:
        if staff_club not in ('rangers','celtic'):
            raise ValueError('Unknown staff club filter.')
        rows=[p for p in rows if p.get('club','').casefold() in (staff_club,staff_club+' fc')]
    for p in rows:
        p['attribute_gains']=sum(v['before'] is not None and v['after'] is not None and v['after']>v['before'] for v in p['attribute_changes'].values()) if previous and not repeated else None
    def value(p):
        if sort == 'kind':
            return {'updated':'Tracked','joined squad':'Newly tracked','left squad':'No longer tracked','baseline':'Baseline'}.get(p['kind'])
        if sort.startswith('delta_'):
            return p['deltas'].get(sort[6:])
        return p.get(sort)
    known=[p for p in rows if value(p) is not None]
    known.sort(key=lambda p:value(p).casefold() if isinstance(value(p),str) else value(p),reverse=direction=='desc')
    rows=known+[p for p in rows if value(p) is None]
    total=len(rows);offset=min(offset,((total-1)//100)*100) if total else 0
    rows=rows[offset:offset+100]
    visible={p['key']:p for p in rows}
    for p in rows:p['trajectory']=[]
    metadata={}
    for n,blob in archives.items():
        endpoint=current if n==selected else previous if n==baseline else decode(blob)
        metadata[n]={k:v for k,v in endpoint.items() if k not in ('players','tracked_keys')}
        if n>selected:continue
        for p in endpoint['players']:
            if p['key'] in visible:
                person=sessions.normalise(p)
                visible[p['key']]['trajectory'].append({'session':n,'game_date':endpoint['date'],**{k:person[k] for k in ('ca','pa','meta','headroom')}})
    items=[]
    for item in ([{'number':0,'played_on':dt.datetime.fromtimestamp(metadata[0]['captured']).date().isoformat(),'status':'reference','notes':'Separate staff reference, not a play session.','started':None,'ended':None}] if 0 in metadata else [])+base['sessions']:
        data=metadata.get(item['number'],{})
        items.append({**item,'captures':1 if data else 0,'game_date':data.get('date'),'captured':data.get('captured'),
                      'source':data.get('source'),'coverage':data.get('coverage'),'generated':data.get('generated')})
    return {**base,'club':kind,'sessions':items,'selected':selected,'baseline':baseline,'rows':rows,
            'meta_scale':None if kind=='staff' else base['meta_scale'],
            'comparison_available':bool(current and previous and not repeated), 'baseline_missing':bool(baseline is not None and not previous),
            'stale_source':repeated,'coverage_changed':False,'population':population,'total':total,'offset':offset,
            'sort':sort,'direction':direction,'page_size':100,'reference_only':selected==0}
