"""An explicitly selected scouting cohort, using the verified season-stat reader."""
from collections import Counter

import role_live_stats
import selection
import world


MAX_ELIGIBLE = 500


def build(reader, members, slot, cohort, read_report, names=lambda uid: None):
    if not slot:
        raise ValueError('Choose a tactical slot for match output.')
    eligible = []
    for player in reader.players:
        if player.address not in members:
            continue
        fit = selection.eligible_fit(player, slot)
        if fit is not None:
            eligible.append((player, fit))
            if len(eligible) > MAX_ELIGIBLE:
                raise ValueError('Over 500 role-eligible players. Narrow the FM list before loading match output.')
    report = read_report([p for p, fit in eligible])
    date = str(reader.today())
    base = {'scope': role_live_stats.SCOPE, 'cohort': cohort, 'date': date,
            'slot': slot[0], 'role': slot[1], 'members': len(members), 'eligible': len(eligible)}
    if not report or not report.get('available') or report.get('game_date') != date:
        return {**base, 'available': False, 'rows': [],
                'message': 'Verified season totals are unavailable for this scan date.'}
    keys = [selection.player_key(player) for player, fit in eligible]
    counts = Counter(keys)
    ranks = world.for_rose(reader)
    rows = []
    for key, (player, fit) in zip(keys, eligible):
        sample = report['players'].get(key)
        if counts[key] != 1 or not sample or not sample.get('minutes'):
            continue
        rows.append({'key': key, 'name': names(player.uid) or player.name or f'UID {player.uid}',
                     'club': player.club_label, 'rating': ranks.slot_score(fit, slot),
                     'minutes': sample['minutes'], 'metrics': sample['metrics']})
    return {**base, 'available': True, 'source': report.get('source'), 'rows': rows}
