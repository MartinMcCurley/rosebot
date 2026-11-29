import sys,unittest,copy,datetime,pathlib,re
sys.path.insert(0,str(pathlib.Path('RoseAI/ui').resolve()))
from types import SimpleNamespace
import ratings,manager,world,engine

def player(address=1,ca=100,positions=None):
    raw={a:50 for a in engine.fm26.ATTRIBUTES+engine.fm26.PERSON_ATTRIBUTES}
    return SimpleNamespace(raw=raw,attributes={a:10 for a in raw},positions=positions or {'GK':20},address=address,uid=7,ca=ca,pa=150,name='Player '+str(address),club='Test',dob=datetime.date(2010,1,1))

class RatingsTests(unittest.TestCase):
    def test_grf_and_hand_calculation(self):
        p=player(); r=ratings.RECORDS['GK']; terms=ratings.POSITION_WEIGHTS['GK']
        expected=sum(w*10 for w in terms.values())/sum(w*(20 if w>0 else 1) for w in terms.values())*r['Weight']
        self.assertAlmostEqual(expected,ratings.score(p.raw,'GK'))
        p.raw['Reflexes']=60
        self.assertGreater(ratings.score(p.raw,'GK'),expected)
        p.raw['InjuryProneness']=100
        self.assertLess(ratings.score(p.raw,'GK'),expected)
    def test_missing_not_rewarded(self):
        p=player(); del p.raw['InjuryProneness']
        self.assertIsNone(ratings.score(p.raw,'GK'))
        del p.raw['Agility']
        self.assertFalse(manager.slot_eligible(p,manager.ROSE_SHAPE[0]))
    def test_cover_cannot_substitute_for_actual_position(self):
        p=player(positions={'AMC':20,'MC':1,'DM':20})
        self.assertFalse(manager.slot_eligible(p,manager.ROSE_SHAPE[5]))
        self.assertTrue(manager.slot_eligible(p,manager.ROSE_SHAPE[8]))
        p.positions['MC']=15
        self.assertTrue(manager.slot_eligible(p,manager.ROSE_SHAPE[8]))
    def test_familiarity_and_no_ca_overtake(self):
        a=player(1,1); b=player(2,200); a.raw['Reflexes']=50.01
        self.assertGreater(manager.slot_rating(a,manager.ROSE_SHAPE[0]),manager.slot_rating(b,manager.ROSE_SHAPE[0]))
        b.positions['GK']=15
        self.assertAlmostEqual(manager.slot_fit(b,manager.ROSE_SHAPE[0]),engine.meta_score(b,'GK'))
    def test_world_same_uid_top_and_rest(self):
        a=player(1,101); b=player(2,100)
        w=world.Rankings([a,b],datetime.date(2033,5,20)); slot=manager.ROSE_SHAPE[0]
        self.assertEqual(w.summary(a,slot)['comparison']['rank'],2)
        self.assertEqual(w.summary(b,slot)['comparison']['rank'],1)
        self.assertEqual(len(w.board(slot)[0]),2)
        self.assertEqual(w.summary(b,slot)['rank'],2)
    def test_no_position_fallback(self):
        p=player(positions={'GK':1,'ST':1})
        self.assertEqual(engine.best_position(p),(None,None))
        self.assertEqual(manager.best_slot_for(p),(None,None))
    def test_depth_and_prospect(self):
        a=player(1,100);b=player(2,90)
        chart,used=manager.depth_chart([a,b]);self.assertEqual(len(used),2)
        manager.prospect_for(manager.ROSE_SHAPE[0],[a,b],chart,used,lambda p:20,lambda ca,pa,age:pa)
    def test_quality_rank_does_not_inherit_tactical_penalty(self):
        a=player(1,100,{'DR':20,'WBR':15}); b=player(2,100,{'WBR':20})
        a.raw['Pace']=100
        w=world.Rankings([a,b],datetime.date(2033,5,20))
        slot=world.position_slot('WBR')
        self.assertEqual(w.summary(a,slot,tactical=False)['rank'],1)
        self.assertEqual(w.summary(a,slot)['rank'],1)
        self.assertEqual(w.natural(a)['position'],'DR')
        self.assertEqual([r['position'] for r in w.natural_positions(a)],['DR'])
        self.assertEqual(engine.best_position(a),('DR',engine.meta_score(a,'DR')))
    def test_meta_stable_when_familiarity_changes(self):
        a=player(positions={'WBR':15})
        before=engine.best_position(a)[1]
        a.positions['WBR']=19
        self.assertEqual(engine.best_position(a)[1],before)
        self.assertEqual(engine.position_fit(a,'WBR'),before)

if __name__=='__main__':
    html=pathlib.Path('RoseAI/ui/index.html').read_text(encoding='utf-8')
    pathlib.Path('agent/results/ui-check.js').write_text(re.search(r'<script>(.*?)</script>',html,re.S).group(1),encoding='utf-8')
    ids=set(re.findall(r'id="([^"]+)"',html)); refs=set(re.findall(r"\$\('#([A-Za-z0-9_-]+)'\)",html)); assert not refs-ids, refs-ids
    unittest.main()
