"""Club UIDs, loan membership, denominators and legacy coverage."""
import datetime as dt
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import club_directory
from rosters import Membership


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        date = dt.date(2027, 2, 15)
        def player(addr, team, ca, age, wage):
            return SimpleNamespace(address=addr, team_addr=team, ca=ca, wage=wage, club='Shared',
                                   dob=date.replace(year=date.year-age) if age else None)
        # Two clubs have exactly the same short name. Player 2 is listed on both
        # and actually playing for club 2. Player 4 appears in two club 1 teams.
        self.players = [player(1, 100, 160, 26, 500), player(2, 200, 100, 20, 1000),
                        player(3, 101, 140, 18, None), player(4, 100, 0, None, 0),
                        player(5, 999, 85, 19, 200), player(6,200,130,28,None)]
        listings = Membership({1000:{100,101}, 2000:{200}}, {
            100:{1,2,4,5}, 101:{3,4}, 200:{2,5,6},
        })
        self.rose = SimpleNamespace(players=self.players, today=lambda:date, loaded_at='test',
                                    build=SimpleNamespace(roster_offsets=(24,56)), rosters=listings)
        self.data = {1012:struct.pack('<I',42), 2012:struct.pack('<I',43),
                     1024:struct.pack('<QQ',3000,3016), 3000:struct.pack('<Q',100),
                     2024:struct.pack('<QQ',4000,4008), 4000:struct.pack('<Q',200)}

    def test_aggregates_unique_players_and_preserves_unknowns(self):
        result = club_directory.build(self.rose, lambda a,n:self.data.get(a,b'')[:n])
        self.assertEqual(result['members'], {'42':[1,3,4], '43':[2,6]})
        rows={r['uid']:r for r in result['rows']}
        a=rows[42]
        self.assertEqual((a['median_age'],a['age_known']), (22,2))
        self.assertEqual((a['first_team_ca'],a['ca_known'],a['first_team_size']), (160,1,2))
        self.assertEqual((a['weekly_wages'],a['wage_known'],a['roster_size']), (500,2,3))
        self.assertEqual((rows[43]['first_team_ca'],rows[43]['weekly_wages']), (115,1000))
        self.assertEqual(a['name'],rows[43]['name'])
        self.data[3000]=struct.pack('<Q',56789)
        a=club_directory.build(self.rose, lambda a,n:self.data.get(a,b'')[:n])['rows'][0]
        self.assertIsNone(a['first_team_ca'])
        self.assertIsNone(a['first_team_size'])

    def test_duplicate_identity_excluded_and_legacy_summary_is_scoped(self):
        self.data[2012]=self.data[1012]
        with self.assertRaisesRegex(ValueError,'uniquely identified'):
            club_directory.build(self.rose, lambda a,n:self.data.get(a,b'')[:n])
        self.rose.directory=lambda:None
        self.rose.member_addresses=lambda uid:{1,3}
        self.rose.managed_budget={'transfer_budget': 0, 'wage_ceiling': 150, 'wage_committed': 170,
                                  'wage_headroom': 0, 'transfer_budget_original': 500}
        result=club_directory.saved(self.rose,42,'Example')
        self.assertEqual(len(result['rows']),1)
        row=result['rows'][0]
        self.assertEqual((row['uid'],row['roster_size'],row['name']), (42,2,'Example'))
        self.assertIsNone(row['first_team_ca'])
        self.assertEqual((row['transfer_budget'],row['wage_headroom']), (0,-20))
        self.assertNotIn('transfer_budget_original', row)
        self.assertNotIn('corporate_facilities', row)
        self.assertIn('managed-club',result['source'])

    def test_full_finance_class_only_on_verified_build_and_signed_coverage(self):
        self.rose.build = club_directory.builds.FM27_2711
        self.rose.module_base = 0x180000000
        full, compact = 0x120000, 0x130000
        full_vtable = self.rose.module_base + self.rose.build.full_finance_vtable
        blob = bytearray(club_directory.fm26.FINANCE_SPAN)
        struct.pack_into('<Q',blob,0,full_vtable)
        for offset,value in [(12,-1100),(1988,0),(2056,150),(2068,170)]:
            struct.pack_into('<i',blob,offset,value)
        blob[0x8ad] = 17
        self.data.update({1000+336:struct.pack('<Q',full), 2000+336:struct.pack('<Q',compact),
                          full:bytes(blob), compact:struct.pack('<Q',full_vtable-0x4d0)})
        def read(address, size):
            if address == compact and size > 8:
                self.fail('read beyond a compact finance record')
            return self.data.get(address,b'')[:size]
        rows = {r['uid']:r for r in club_directory.build(self.rose,read)['rows']}
        self.assertEqual((rows[42]['bank_balance'], rows[42]['transfer_budget'], rows[42]['wage_headroom'],
                          rows[42]['corporate_facilities']), (-1100,0,-20,17))
        self.assertNotIn('transfer_budget',rows[43])
        self.assertNotIn('corporate_facilities',rows[43])
        blob[0x8ad] = 255
        self.data[full] = bytes(blob)
        self.assertNotIn('corporate_facilities',club_directory.build(self.rose,read)['rows'][0])
        self.data[full] = bytes(blob[:60])
        self.assertNotIn('bank_balance',club_directory.build(self.rose,read)['rows'][0])

    def test_saved_directory_does_not_lend_managed_budget_to_other_clubs(self):
        self.rose.directory=lambda:{'date':'2027-02-15','rows':[{'uid':42},{'uid':43}]}
        self.rose.managed_budget={'transfer_budget':500}
        result=club_directory.saved(self.rose,42,'Home')
        self.assertEqual(result['rows'],[{'uid':42,'transfer_budget':500},{'uid':43}])
