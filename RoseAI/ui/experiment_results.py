"""Paired, venue-aware estimates with explicit failed/missing observations."""
import math
import random
from statistics import mean, stdev

from experiment_inputs import digest, integer, scenario3


def engine_identity(provenance):
    compatibility = provenance.get('engine_compatibility', {})
    return {'dll': provenance.get('native_dll_sha256') or compatibility.get('actual_dll_sha256'),
            'resources': provenance.get('engine_resource_fingerprint') or compatibility.get('resource_fingerprint'),
            'host': provenance.get('host_sha256')}


def ingest(task, package, identity=None):
    """Reject unrelated, partial or mixed-engine exports before recording observations."""
    if not isinstance(package, dict) or not all(k in package for k in ('summary', 'scenarios', 'provenance')):
        raise ValueError('Import the complete native job export, including scenarios and provenance.')
    native = package['scenarios']
    if set(native) != {'B'} or digest(scenario3(native['B'])) != task['scenario_hash']:
        raise ValueError('Result inputs do not match this frozen task. No results were imported.')
    provenance = package['provenance']
    if provenance.get('seeds') != task['seeds']:
        raise ValueError('Result seeds differ from the pre-registered task.')
    actual = engine_identity(provenance)
    if any(not isinstance(v, str) or len(v) != 64 for v in actual.values()):
        raise ValueError('Native DLL, host and resource fingerprints are required.')
    if identity and actual != identity:
        raise ValueError('Engine or adapter changed. Start a new experiment; results cannot be pooled.')
    runs, seen, rejected = [], set(), []
    for run in package['summary'].get('runs', []):
        seed = run.get('seed')
        if type(seed) is not int or seed not in task['seeds'] or run.get('variant') != 'B' or seed in seen:
            raise ValueError('Unexpected or duplicate seed/variant in results.')
        seen.add(seed)
        try:
            result = run['result']
            if result.get('full_match_completed') is not True:
                raise ValueError('Match did not finish naturally.')
            scores = result['score']
            if len(scores) != 2:
                raise ValueError('Invalid score.')
            for score in scores:
                integer(score, 0, 100, 'Final score')
            teams = run['statistics']['teams']
            if len(teams) != 2:
                raise ValueError('Final team statistics missing.')
            for team in teams:
                xg = team['xg']
                if type(xg) not in (float, int) or not math.isfinite(xg) or not 0 <= xg <= 100:
                    raise ValueError('Invalid final xG.')
            side = task['side']
            gf, ga = scores[side], scores[1-side]
            runs.append({'seed': seed, 'goals_for': gf, 'goals_against': ga,
                         'goal_difference': gf-ga, 'points': 3 if gf > ga else 1 if gf == ga else 0,
                         'xg_difference': teams[side]['xg'] - teams[1-side]['xg'],
                         'xg': teams[side]['xg'], 'xga': teams[1-side]['xg']})
        except (KeyError, TypeError, ValueError) as error:
            rejected.append({'seed': seed, 'error': str(error)})
    failures = package['summary'].get('failures', [])
    return {'task': task['id'], 'identity': actual, 'runs': runs, 'rejected': rejected,
            'failures': failures, 'missing': sorted(set(task['seeds']) - {r['seed'] for r in runs}),
            'package_hash': digest(package), 'native_job': package['summary'].get('id'),
            'status': package['summary'].get('status')}


def interval(samples, comparisons, seed):
    n = len(samples)
    if not n:
        return {'n': 0, 'mean': None, 'lower': None, 'upper': None, 'standard_error': None}
    avg = mean(samples)
    if n < 2:
        return {'n': n, 'mean': avg, 'lower': None, 'upper': None, 'standard_error': None}
    rng = random.Random(seed)
    repetitions = max(4000, comparisons * 200)
    boots = sorted(sum(samples[rng.randrange(n)] for _ in range(n))/n for _ in range(repetitions))
    tail = .025 / max(1, comparisons)
    return {'n': n, 'mean': avg, 'lower': boots[int(tail * repetitions)],
            'upper': boots[min(repetitions-1, math.ceil((1-tail)*repetitions)-1)],
            'standard_error': stdev(samples)/math.sqrt(n)}


def report(plan, receipts):
    index = {}
    failures = rejected = 0
    for task in plan['tasks']:
        receipt = receipts.get(task['id'], {})
        failures += len(receipt.get('failures', []))
        rejected += len(receipt.get('rejected', []))
        index[(task['stage'], task['context'], task['variant'])] = {r['seed']: r for r in receipt.get('runs', [])}
    comparisons = len(plan['variants']) - 1
    rows = []
    metrics = ('xg_difference', 'goal_difference', 'points', 'goals_for', 'goals_against')
    for variant in plan['variants'][1:]:
        row = {'id': variant['id'], 'name': variant['name'], 'change': variant['change']}
        for stage, seeds in plan['stages'].items():
            pairs = {}
            for context in plan['contexts']:
                baseline = index[(stage, context['id'], 'baseline')]
                changed = index[(stage, context['id'], variant['id'])]
                pairs[context['id']] = {s: {k: changed[s][k]-baseline[s][k] for k in metrics}
                    for s in set(baseline) & set(changed)}
            common = set(seeds).intersection(*(set(p) for p in pairs.values()))
            # Each seed is a cluster: average its fixed opponents/venues before uncertainty.
            samples = {k: [mean(p[s][k] for p in pairs.values()) for s in sorted(common)] for k in metrics}
            stats = interval(samples['xg_difference'], comparisons, plan['hash']+variant['id']+stage)
            by_context = [{**c, 'n': len(pairs[c['id']]),
                'xg_difference': mean(v['xg_difference'] for v in pairs[c['id']].values()) if pairs[c['id']] else None}
                for c in plan['contexts']]
            change = variant['change'].get('display_delta')
            row[stage] = {**stats, 'expected_seed_clusters': len(seeds),
                'paired_matches': sum(len(p) for p in pairs.values()),
                'expected_pairs': len(seeds)*len(pairs), 'complete': len(common) == len(seeds),
                'metrics': {k: mean(v) if v else None for k, v in samples.items()},
                'per_point': stats['mean']/change if change and stats['mean'] is not None else None,
                'contexts': by_context}
        validation, exploration = row['validation'], row['exploration']
        supported = (validation['complete'] and exploration['complete'] and validation['n'] >= 30
                     and validation['lower'] is not None and validation['lower'] > plan['minimum_effect']
                     and exploration['mean'] is not None and exploration['mean'] > 0)
        if supported:
            tier = 'supported in tested setup'
        elif validation['n'] < 2 or not validation['complete'] or not exploration['complete']:
            tier = 'incomplete'
        elif validation['upper'] is not None and validation['upper'] < -plan['minimum_effect']:
            tier = 'worse in tested setup'
        elif validation['mean'] > plan['minimum_effect'] and exploration['mean'] > 0:
            tier = 'promising; more evidence needed'
        else:
            tier = 'inconclusive'
        row['evidence'] = tier
        row['warnings'] = list(variant['change'].get('warnings', []))
        if validation['n'] < 30:
            row['warnings'].append('Fewer than 30 independent validation seed clusters.')
        if len({c['opponent'] for c in plan['contexts']}) == 1:
            row['warnings'].append('Only one opponent: do not generalize to a league.')
        if len({c['venue'] for c in plan['contexts']}) == 1:
            row['warnings'].append('Only one venue tested.')
        if not validation['complete']:
            row['warnings'].append('Missing/failed pairs are excluded; incomplete evidence cannot be supported.')
        rows.append(row)
    absolute = []
    for stage in plan['stages']:
        for variant in plan['variants']:
            observations = [r for c in plan['contexts'] for r in index[(stage, c['id'], variant['id'])].values()]
            absolute.append({'stage': stage, 'variant': variant['id'], 'name': variant['name'],
                'n': len(observations), 'expected': len(plan['stages'][stage])*len(plan['contexts']),
                'metrics': {k: mean(r[k] for r in observations) if observations else None
                            for k in (*metrics, 'xg', 'xga')},
                'wins': sum(r['points'] == 3 for r in observations),
                'draws': sum(r['points'] == 1 for r in observations),
                'losses': sum(r['points'] == 0 for r in observations)})
    valid = sum(len(r.get('runs', [])) for r in receipts.values())
    return {'rows': rows, 'valid_matches': valid, 'expected_matches': plan['total_matches'],
            'missing_matches': plan['total_matches']-valid, 'failed_attempts': failures,
            'rejected_matches': rejected, 'family_comparisons': comparisons, 'absolute': absolute,
            'interval': 'Approximate 95% family-wise percentile bootstrap intervals, Bonferroni adjusted across pre-registered changes; seed-cluster resampling.',
            'note': 'xG difference is the pre-registered primary outcome. Goals and points are descriptive. Controlled conditions; results do not establish career-match equivalence or training gains.'}
