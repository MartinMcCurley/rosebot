"""Bounded population history, separate staff provenance, and server-side paging."""
from contextlib import closing
import datetime as dt
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'RoseAI/ui'))
import growth
import sessions
import matchlab


def person(n,ca=100,pa=160,club='Other'):
    return {'key':str(n),'name':f'Person {n:03}','id':str(n),'ca':ca,'pa':pa,'club':club,
            'attributes':{a:60 for weights in matchlab.WEIGHTS.values() for a in weights},'positions':{'MC':20}}


class GrowthTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/'history.sqlite3'

    def archive(self,n,kind,players,source_id='x',date='2026-10-10'):
        payload={'players':players,'date':date,'captured':time.time(),'source':'test export',
                 'source_id':source_id,'generated':date+'T10:00:00','coverage':'test'}
        with closing(sessions.connect(self.path)) as db,db:growth.save(db,n,kind,payload)

    def test_staff_threshold_followed_clubs_and_previous_keys(self):
        rows=[person(1,pa=169),person(2,pa=170),person(3,pa=100,club='Rangers FC'),person(4,pa=90,club='Celtic FC'),person(5,pa=100)]
        source={'game':'FM27','date':'2026-10-10','generated':'2026-11-15T10:00:00'}
        payload=growth.staff_payload({'rows':rows,'source':source},time.time(),{'staff:5'})
        self.assertEqual([p['key'] for p in payload['players']],['staff:2','staff:3','staff:4','staff:5'])
        with self.assertRaises(ValueError):growth.staff_payload({'rows':rows,'source':{**source,'game':'FM26'}},time.time())

    def test_reference_is_not_a_session_and_has_no_player_meta(self):
        staff={**person(1,club='Rangers FC'),'entity':'staff','attributes':{'Coaching':15}}
        self.archive(0,'staff',[staff])
        report=growth.report('staff',path=self.path)
        self.assertEqual(report['selected'],0);self.assertEqual(report['next_number'],2)
        self.assertTrue(report['reference_only']);self.assertIsNone(report['rows'][0]['meta'])
        self.assertEqual(len(sessions.report(path=self.path)['sessions']),1)

    def test_same_or_older_staff_export_never_claims_growth(self):
        self.archive(0,'staff',[{**person(1),'entity':'staff'}])
        self.archive(1,'staff',[{**person(1,ca=105),'entity':'staff'}])
        report=growth.report('staff',1,path=self.path)
        self.assertTrue(report['stale_source']);self.assertFalse(report['comparison_available'])
        self.assertIsNone(report['rows'][0]['deltas']['ca'])

    def test_new_staff_export_has_attribute_and_ability_growth(self):
        before={**person(1),'entity':'staff','attributes':{'Coaching':15}}
        after={**before,'ca':102,'attributes':{'Coaching':16}}
        self.archive(0,'staff',[before],date='2026-10-09')
        self.archive(1,'staff',[after],source_id='new')
        report=growth.report('staff',1,path=self.path)
        self.assertTrue(report['comparison_available'])
        self.assertEqual(report['rows'][0]['deltas']['ca'],2)
        self.assertEqual(report['rows'][0]['attribute_gains'],1)
        self.assertEqual(report['rows'][0]['attribute_changes']['Coaching'],{'before':15,'after':16})

    def test_filter_sort_then_page_across_entire_world_pool(self):
        people=[person(n,ca=n+1) for n in range(150)]
        self.archive(1,'world',people)
        first=growth.report('world',path=self.path,sort='ca',direction='desc')
        self.assertEqual(first['total'],150);self.assertEqual(len(first['rows']),100)
        self.assertEqual(first['rows'][0]['ca'],150)
        second=growth.report('world',path=self.path,sort='ca',direction='desc',offset=100)
        self.assertEqual(second['rows'][0]['ca'],50)
        self.assertEqual(growth.report('world',path=self.path,search='Person 149')['total'],1)
        self.assertEqual(growth.tracked_keys(path=self.path),{str(n) for n in range(150)})

    def test_capture_compresses_both_populations_in_session_transaction(self):
        sessions.start(path=self.path)
        world={'date':'2026-10-10','captured':time.time(),'players':[person(1)]}
        staff={**world,'players':[{**person(2),'entity':'staff'}]}
        sessions.capture(2,time.time()+1,'2026-10-10',[person(3)],world=world,staff=staff,finish=True,path=self.path)
        self.assertEqual(growth.report('world',path=self.path)['rows'][0]['key'],'1')
        self.assertEqual(growth.report('staff',path=self.path)['rows'][0]['key'],'2')
        with self.assertRaises(ValueError):sessions.capture(2,time.time()+2,'2026-10-11',[person(3)],world=world,path=self.path)


if __name__=='__main__':unittest.main()
