import sys,pickle,pathlib
sys.path.insert(0,r'C:\projects\rosebot\RoseAI\ui')
import engine,manager
def save_snapshot(r):
    ms=manager.managers(r)
    me=next(m for m in ms if m['name']=='Martin McCurley' and m['team'])
    team=int(me['team'],16)
    club=r.u64(team+engine.fm26.OFF_T_CLUB)
    clubteams={p.team_addr for p in r.players if p.team_addr and p.club==me['club'] and r.u64(p.team_addr+engine.fm26.OFF_T_CLUB)==club}
    data={'players':r.players,'date':r.today(),'manager':me,'clubteams':clubteams}
    pathlib.Path('agent/results/ratings_snapshot.pkl').write_bytes(pickle.dumps(data))
    print({'players':len(r.players),'date':str(r.today()),'manager':me,'squad':sum(p.team_addr in clubteams for p in r.players)},flush=True)

if __name__=='__main__':
    r=engine.Rose()
    assert r.attach(),r.error
    save_snapshot(r)
