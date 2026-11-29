"""Build sheet data from a validated snapshot and the configured phase shape."""
import argparse
import json
import pickle
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'RoseAI/ui'))
import engine
import anchors
import manager
import matchlab
import selection
import tactic_config
import world

def build(snapshot, config):
    ps, today = snapshot['players'], snapshot['date']
    if not ps or any(getattr(p, 'gender', None) != 'men' for p in ps):
        raise ValueError("Sheet export requires a verified men's-only snapshot; rescan first.")
    squad = [p for p in ps if p.team_addr in snapshot['clubteams']]
    shape = tactic_config.validate(config)
    ranks = world.Rankings(ps, today)
    used, sections, tactical = set(), [], []

    def row(p, slot=None):
        if slot:
            meta_pos = slot[3][0]
            meta = ranks.slot_score(manager.slot_fit(p, slot), slot)
            potential = ranks.slot_score(selection.potential_fit(p, slot), slot)
            breakdown = ranks.explanation(selection.explain(p, slot), slot)['role_breakdown']
        else:
            meta_pos, meta = ranks.best(p.raw, p.positions)
            potential = ranks.position_score(matchlab.potential_score(p.raw, meta_pos, p.ca, p.pa), meta_pos) if meta_pos else None
            breakdown = None
        return {'name': p.name or f'Unnamed player ({p.uid})',
                'age': today.year-p.dob.year-((today.month,today.day)<(p.dob.month,p.dob.day)) if p.dob else None,
                'ca': p.ca, 'pa': p.pa if 1 <= p.pa <= 200 else None,
                'meta': round(meta, 2) if meta is not None else None,
                'potential_meta': round(potential, 2) if potential is not None else None,
                'fit': round(meta, 2) if slot and meta is not None else None,
                'role_breakdown': breakdown,
                'world': ranks.natural(p), 'natural_world': ranks.natural_positions(p),
                'tactical_world': ranks.summary(p,slot) if slot else None,
                'meta_pos': meta_pos, 'natural': '/'.join(p.natural_positions),
                'phase_familiarity': ' / '.join(f'{pos} {p.positions.get(pos,0)}/20' for pos in manager.slot_phases(slot)) if slot else '',
                'squad': 'First team' if p.team_addr==int(snapshot['manager']['team'],16) else 'Other club squad',
                'wage': p.wage, 'value': p.value or None,
                'expiry': str(p.contract_expiry) if p.contract_expiry else '',
                'uid': str(p.uid), 'addr': hex(p.address)}

    for slot in shape:
        sid, ip_role, oop_role = slot[:3]
        label = f'{sid} | {ip_role} IP / {oop_role} OOP'
        board, _ = ranks.board(slot)
        members = sorted((p for p in squad if manager.slot_eligible(p,slot)),
                         key=lambda p:(-manager.slot_fit(p,slot),-p.ca,p.address))
        used.update(p.address for p in members)
        section = {'label': label, 'sid': sid, 'population': len(board), 'foot_rule': selection.foot_rule(slot)}
        sections.append({**section, 'players': [row(p, slot) for p in members]})
        tactical.append({**section, 'rows': board[:10]})
    sections.append({'label':'Unassigned | no established fit in target shape', 'sid':'none',
                     'players':[row(p) for p in sorted(squad,key=lambda p:(-p.ca,p.address)) if p.address not in used], 'population':0})
    tops = []
    for pos in matchlab.POSITIONS:
        board, _ = ranks.board(world.position_slot(pos), tactical=False)
        tops.append({'label':pos, 'sid':pos, 'rows':board[:10], 'population':len(board)})
    for group in tops + tactical:
        for p in group['rows']:
            if not 1 <= p['pa'] <= 200:
                p['pa'] = None
    first_team = [p for p in squad if p.team_addr == int(snapshot['manager']['team'],16)]
    picked = selection.assign(first_team, shape)
    xi = [{'slot':s[0], 'position':s[3][0], **row(picked[s[0]],s)} for s in shape if s[0] in picked]
    assert len({r['addr'] for r in xi}) == len(xi)
    assert {p.address for p in squad} == used | {int(r['addr'],16) for r in sections[-1]['players']}
    for entry in [p for s in sections for p in s['players']] + xi:
        for summary in [entry['world'], entry['tactical_world']] + entry['natural_world']:
            if summary:
                summary.pop('top10', None)
    return {'model_version':engine.matchlab.PROFILE['id'], 'meta_scale':anchors.SCALE_ID, 'selection_version':selection.MODEL_VERSION,
            'date':str(today), 'count':len(squad), 'first_team_count':len(first_team),
            'total_players':len(ps), 'sections':sections, 'tops':tops,
            'tactical_tops':tactical, 'manager':snapshot['manager'], 'xi':xi,
            'build':snapshot['build'], 'formation':config['name'], 'player_scope':'men'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = build(pickle.loads(args.snapshot.read_bytes()), json.loads(args.config.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'date':result['date'], 'count':result['count'],
                      'groups':[(s['sid'],len(s['players'])) for s in result['sections']],
                      'xi':[(r['slot'],r['name'],r['fit']) for r in result['xi']]},ensure_ascii=True))
