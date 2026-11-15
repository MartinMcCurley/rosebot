"""Club roster membership must not leak players from similarly named clubs."""
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import manager


class ClubRosterTests(unittest.TestCase):
    def test_includes_reserves_and_youth_but_rejects_short_name_collisions(self):
        players = [SimpleNamespace(team_addr=team, club=name)
                   for team, name in ((100, 'Ranger'), (200, 'Ranger'),
                                      (200, 'Ranger'), (300, 'Ranger'),
                                      (400, 'Other'), (0, None))]
        reads = []
        def read(address):
            reads.append(address)
            return {148: 900, 248: 900, 348: 999}[address]
        rose = SimpleNamespace(players=players, u64=read)
        self.assertEqual(manager.club_roster(rose, 100, players[:1]), players[:3])
        self.assertEqual(reads, [148, 248, 348])

    def test_unreadable_club_keeps_selected_team_only(self):
        players = [SimpleNamespace(team_addr=team, club='Ranger') for team in (100, 200)]
        rose = SimpleNamespace(players=players, u64=lambda address: 0)
        self.assertEqual(manager.club_roster(rose, 100, players[:1]), players[:1])


if __name__ == '__main__':
    unittest.main()
