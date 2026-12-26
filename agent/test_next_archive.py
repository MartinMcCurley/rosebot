import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RoseAI/ui'))
import next_archive
import season_snapshots


class NextArchiveTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / 'archive.sqlite3'
        self.references = Path(directory.name) / 'historical.json'
        self.enterContext(patch.object(next_archive, 'HISTORICAL', self.references))
        self.attrs = next_archive._config().namespace.attributes_for_group('ST')
        self.library = [{'id': name, 'name': name, 'attributes': self.ratings(rating), 'snapshot_age': 17,
                         'source': 'Test fixture', 'reference_kind': 'historical', 'position_group': 'ST',
                         'tier': 'all_time'}
                        for name, rating in [('First striker', 14), ('Second striker', 6)]]
        self.references.write_text(json.dumps(self.library), encoding='utf-8')

    def ratings(self, rating):
        return dict.fromkeys(self.attrs, rating)

    def player(self, uid=1, rating=14, age=17, **extra):
        return {'key': f'{uid:024x}', 'uid': uid, 'name': f'Player {uid}', 'club': 'Rangers',
                'age': age, 'pa': 181, 'ca': 130, 'positions': {'ST': 20}, 'attributes': self.ratings(rating),
                'prospect': age <= 20, **extra}

    def capture(self, stamp, players, scope='A'):
        return season_snapshots.capture_due(self.db, scope, stamp, lambda: {
            'players': players, 'staff': [], 'coverage': {}})['snapshot']['id']

    def test_birth_profile_promotion_is_idempotent_and_changes_future_only(self):
        self.assertIsNone(next_archive.view(self.db, 'A')['snapshot'])
        original = self.player(rating=18)
        march = self.capture('2027-03-24', [original])
        observed = next_archive.view(self.db, 'A', march)
        self.assertEqual(observed['tiers']['all_time'], 180)
        chosen = {'snapshot_id': march, 'key': original['key'], 'tier': 'club_great', 'position_group': 'ST'}
        with ThreadPoolExecutor(max_workers=2) as workers:
            responses = list(workers.map(lambda _: next_archive.promote(self.db, 'A', chosen), range(2)))
        self.assertEqual(*responses)
        ref = responses[0]['legend']
        self.assertEqual((ref['name'], ref['snapshot_age'], ref['min_pa'], ref['effective_after']),
                         ('Player 1', 17, 160, '2027-03-24'))
        self.assertEqual((ref['attributes'], ref['player_key']), (original['attributes'], original['key']))
        with self.assertRaises(ValueError):
            next_archive.promote(self.db, 'A', {**chosen, 'tier': 'all_time'})
        with self.assertRaises(LookupError):
            next_archive.promote(self.db, 'B', chosen)
        self.capture('2027-06-01', [self.player(rating=20, age=18), self.player(2, rating=18)])
        later = next_archive.view(self.db, 'A')
        rows = {r['uid']: r for r in later['rows']}
        self.assertEqual(rows[2]['label'], 'The Next Player 1')
        self.assertEqual(rows[2]['coverage'], 100)
        self.assertNotEqual(rows[1]['closest'], 'Player 1')
        self.assertNotEqual(later['model_version'], observed['model_version'])
        self.assertEqual(next_archive.view(self.db, 'A', march)['rows'], observed['rows'])
        self.assertEqual(next_archive.history(self.db, 'B', original['key'])['history'], [])

    def test_history_keeps_old_scores_and_tracks_development_after_twenty(self):
        p = self.player()
        self.capture('2027-03-24', [p])
        first = next_archive.view(self.db, 'A')
        self.capture('2027-06-01', [self.player(2), p])
        self.capture('2032-06-01', [self.player(age=22, followed=True, ca=175)])
        next_archive.sync(self.db, 'A')
        self.references.write_text('[]', encoding='utf-8')
        timeline = next_archive.history(self.db, 'A', p['key'])['history']
        self.assertEqual([r['status'] for r in timeline], ['headline', 'headline', 'development'])
        self.assertEqual(timeline[0]['label'], 'The Next First striker')
        self.assertEqual(timeline[0]['score'], timeline[1]['score'])
        self.assertEqual({r['model_version'] for r in timeline}, {first['model_version']})
        self.assertEqual((timeline[-1]['ca'], timeline[-1]['label']), (175, None))
        self.capture('2033-01-01', [p])
        with ThreadPoolExecutor(max_workers=2) as workers:
            list(workers.map(lambda _: next_archive.sync(self.db, 'A'), range(2)))
        updated = next_archive.history(self.db, 'A', p['key'])['history']
        self.assertEqual(updated[:-1], timeline)
        self.assertEqual(updated[-1]['reference_kind'], 'illustrative')
        self.assertIsNone(updated[-1]['label'])
        self.assertNotEqual(updated[-1]['model_version'], timeline[-1]['model_version'])

    def test_cross_career_age_position_coverage_and_identity_validation(self):
        youth = self.player()
        sparse = self.player(2, attributes={'Finishing': 17})
        adult = self.player(3, age=26, followed=True)
        other = self.capture('2027-03-24', [youth], scope='B')
        local = self.capture('2027-03-24', [youth, sparse, adult])
        base = {'key': youth['key'], 'tier': 'club_great', 'position_group': 'ST', 'snapshot_id': local}
        for override in ({'key': sparse['key']}, {'key': adult['key']}, {'position_group': 'DC'},
                         {'tier': 'typo'}, {'key': 'unknown'}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                next_archive.promote(self.db, 'A', {**base, **override})
        with self.assertRaises(LookupError):
            next_archive.view(self.db, 'A', other)
        with self.assertRaises(ValueError):
            next_archive.history(self.db, 'A', '')

    def test_headline_allocation_uses_strongest_three_in_each_career_date(self):
        people = [self.player(uid, rating) for uid, rating in [(5, 12), (4, 14), (3, 13), (2, 14), (1, 14)]]
        self.capture('2027-03-24', people)
        self.capture('2027-03-24', [people[0]], scope='B')
        results = next_archive.view(self.db, 'A')
        self.assertEqual(results['max_labels_per_legend'], 3)
        headlines = [p for p in results['rows'] if p['status'] == 'headline']
        self.assertEqual({p['uid'] for p in headlines}, {1, 2, 4})
        notes = [p for p in results['rows'] if p['status'] == 'provisional']
        self.assertEqual({p['uid'] for p in notes}, {3, 5})
        self.assertTrue(all(p['reason'] == 'legend headline limit (3)' and p['closest'] == 'First striker' for p in notes))
        self.assertEqual(next_archive.view(self.db, 'B')['rows'][0]['status'], 'headline')
        self.capture('2027-06-01', [p for p in people if p['uid'] != 1])
        june = next_archive.view(self.db, 'A')['rows']
        self.assertEqual({p['uid'] for p in june if p['status'] == 'headline'}, {2, 3, 4})
        timeline = next_archive.history(self.db, 'A', self.player(3)['key'])['history']
        self.assertEqual([p['status'] for p in timeline], ['provisional', 'headline'])

    def test_previous_cohort_keys_survive_absent_observations_and_migration(self):
        prospect, academy = self.player(), self.player(2, pa=135, prospect=False, club_youth=True)
        self.capture('2027-03-24', [prospect, academy])
        self.capture('2027-03-24', [self.player(3)], scope='B')
        calls = []
        def collect(keys):
            calls.append(keys)
            return {'players': [], 'staff': [], 'coverage': {}}
        for day in ('2027-06-01', '2028-01-01'):
            season_snapshots.capture_due(self.db, 'A', day, collect, track_prospects=True)
        self.assertEqual(calls, [{prospect['key'], academy['key']}] * 2)


if __name__ == '__main__':
    unittest.main()
