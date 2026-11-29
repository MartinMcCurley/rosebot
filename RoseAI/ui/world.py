"""One ranking policy for the UI and spreadsheet, over the loaded save."""
import engine
import manager
import selection


class Rankings:
    def __init__(self, players, today):
        self.players = players
        self.today = today
        self.boards = {}

    def board(self, slot, tactical=True, model="matchlab"):
        if not tactical:
            slot = position_slot(manager.slot_phases(slot)[0])
            model = "matchlab"
        role = selection.role_profile(slot) if model == "matchlab" else None
        key = (selection.MINIMUM, selection.MODEL_VERSION, engine.matchlab.PROFILE["id"], tactical,
               manager.slot_phases(slot), selection.required_foot(slot), selection.preferred_foot(slot),
               selection.minimum_oop_familiarity(slot),
               selection.minimum_with_natural_partner(slot),
               tuple(slot[1:3]) if model == "role" else (), role, slot[13] if role else 0, model)
        if key not in self.boards:
            pool = []
            for p in self.players:
                score = selection.eligible_fit(p, slot, threshold=None if tactical else 15, model=model)
                if score is not None:
                    pool.append((p, score))
            pool.sort(key=lambda entry: (-entry[1], -entry[0].ca, entry[0].address))
            rows = []
            for rank, (p, score) in enumerate(pool, 1):
                age = None
                if p.dob:
                    age = self.today.year - p.dob.year - (
                        (self.today.month, self.today.day) < (p.dob.month, p.dob.day))
                rows.append({'rank': rank, 'addr': '0x%x' % p.address,
                             'name': p.name or 'Unnamed player (%s)' % p.uid,
                             'club': p.club, 'age': age, 'ca': p.ca, 'pa': p.pa,
                             'score': score})
            self.boards[key] = (rows, {r['addr']: r for r in rows})
        return self.boards[key]

    def summary(self, player, slot, tactical=True, model="matchlab"):
        rows, by_address = self.board(slot, tactical, model)
        entry = by_address.get('0x%x' % player.address)
        if not entry:
            return None
        rank = entry['rank']
        comparison = rows[1] if rank == 1 and len(rows) > 1 else rows[0] if rank > 1 else None
        return {'rank': rank, 'position': manager.slot_phases(slot)[0], 'score': entry['score'], 'population': len(rows),
                **({'slot': slot[0], 'role': slot[1]} if tactical else {}),
                'comparison': comparison, 'top10': rows[:10],
                'metric': ('Role fit' if model == 'role' else 'IP Meta') if tactical else 'Position Meta',
                'scope': (f'Loaded save; IP Meta; minimum familiarity {selection.familiarity_rule(slot)}'
                          if tactical else f'Loaded save; position minimum {selection.minimum(manager.slot_phases(slot)[0], 15)}/20; attribute score only')}

    def natural(self, player):
        position, _ = engine.best_position(player)
        return self.summary(player, position_slot(position), tactical=False) if position else None

    def natural_positions(self, player):
        positions = [pos for pos in engine.matchlab.POSITIONS
                     if player.positions.get(pos, 0) == 20]
        return [s for pos in positions
                if (s := self.summary(player, position_slot(pos), tactical=False))]


def position_slot(position):
    return (position, position, position, [position])


def for_rose(rose):
    cached = getattr(rose, '_world_rankings', None)
    if cached is None or cached.players is not rose.players or cached.today != rose.today():
        cached = rose._world_rankings = Rankings(rose.players, rose.today())
    return cached
