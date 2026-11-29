import sys,pickle,json,pathlib
sys.path.insert(0,str(pathlib.Path('RoseAI/ui').resolve()))
import engine,manager,world,matchlab,anchors
x=pickle.loads(pathlib.Path('agent/results/ratings_snapshot.pkl').read_bytes())
ps=x['players']; squad=[p for p in ps if p.team_addr in x['clubteams']]
ranks=world.Rankings(ps,x['date'])
groups=[('BGK / SK','GK'),('AWB / WB - left','WBL'),('BCB / WCB and CB - centre backs','DC'),('AWB / WB - right','WBR'),('CHM / DM - central midfield','MCL'),('AP / SCM','AMC'),('CFD / SCF - strikers','STL')]
slots={s[0]:s for s in manager.ROSE_SHAPE}; used=set(); sections=[]; tops=[]
for label,sid in groups:
    slot=slots[sid]; board,_=ranks.board(slot)
    members=sorted([p for p in squad if manager.slot_eligible(p,slot)],key=lambda p:(-manager.slot_fit(p,slot),-p.ca,p.address))
    arr=[]
    for p in members:
        w=ranks.summary(p,slot); used.add(p.address)
        age=x['date'].year-p.dob.year-((x['date'].month,x['date'].day)<(p.dob.month,p.dob.day)) if p.dob else None
        arr.append({'name':p.name,'age':age,'ca':p.ca,'pa':p.pa,'meta':round(w['score'],2),'fit':round(w['score'],2),'world':ranks.natural(p),'natural_world':ranks.natural_positions(p),'tactical_world':w,'meta_pos':manager.slot_position(slot),'phase_familiarity':' / '.join('%s %d/20'%(pos,p.positions.get(pos,0)) for pos in manager.slot_phases(slot)),'natural':'/'.join(p.natural_positions),'squad':'First team' if p.team_addr==int(x['manager']['team'],16) else 'Other club squad','wage':p.wage,'asking':manager.asking_price(p),'expiry':str(p.contract_expiry) if p.contract_expiry else '', 'uid':str(p.uid),'addr':hex(p.address)})
    sections.append({'label':label,'sid':sid,'players':arr,'population':len(board)})
    tops.append({'label':label,'sid':sid,'rows':board[:10],'population':len(board)})
unassigned=[]
for p in squad:
    if p.address not in used:
        age=x['date'].year-p.dob.year-((x['date'].month,x['date'].day)<(p.dob.month,p.dob.day)) if p.dob else None
        pos, meta = ranks.best(p.raw, p.positions)
        unassigned.append({'name':p.name,'age':age,'ca':p.ca,'pa':p.pa,'meta':round(meta,2) if meta is not None else None,'fit':None,'world':ranks.natural(p),'natural_world':ranks.natural_positions(p),'tactical_world':None,'meta_pos':pos,'phase_familiarity':'','natural':'/'.join(p.natural_positions),'squad':'First team' if p.team_addr==int(x['manager']['team'],16) else 'Other club squad','wage':p.wage,'asking':manager.asking_price(p),'expiry':str(p.contract_expiry) if p.contract_expiry else '', 'uid':str(p.uid),'addr':hex(p.address)})
sections.append({'label':'Unassigned - no eligible IP position','sid':'none','players':unassigned,'population':0})
tactical_tops=tops; tops=[]
for pos in matchlab.POSITIONS:
    board,_=ranks.board(world.position_slot(pos),tactical=False)
    tops.append({'label':pos,'sid':pos,'rows':board[:10],'population':len(board)})
data={'meta_scale':anchors.SCALE_ID,'model_version':engine.matchlab.PROFILE['id'],'date':str(x['date']),'count':len(squad),'total_players':len(ps),'sections':sections,'tops':tops,'tactical_tops':tactical_tops,'manager':x['manager']}
pathlib.Path('agent/results/ratings_sheet.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
checks=[]
for p in ps:
    if p.name in ('Rui Tavares','Kiyani Sellars'):
        checks.append({'name':p.name,'meta':ranks.best(p.raw,p.positions),'fit':ranks.slot_score(manager.slot_fit(p,slots['WBR']),slots['WBR']), 'natural_ranks':[(w['position'],w['rank']) for w in ranks.natural_positions(p)],'tactical_rank':ranks.summary(p,slots['WBR'])['rank']})
print(json.dumps({'players':len(ps),'squad':len(squad),'unassigned':len(unassigned),'checks':checks}))
