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
        key = (tactical, manager.slot_phases(slot), tuple(slot[1:3]) if model == "role" else (), model if tactical else "matchlab")
        if key not in self.boards:
            pool = [p for p in self.players if p.ca > 0
                    and manager.attributes_loaded(p)
                    and selection.eligible(p, slot, model=model if tactical else "matchlab")]
            score = (lambda p: selection.fit(p, slot, model)) if tactical else (
                lambda p: engine.meta_score(p, manager.slot_phases(slot)[0]))
            pool.sort(key=lambda p: (-score(p), -p.ca, p.address))
            rows = []
            for rank, p in enumerate(pool, 1):
                age = None
                if p.dob:
                    age = self.today.year - p.dob.year - (
                        (self.today.month, self.today.day) < (p.dob.month, p.dob.day))
                rows.append({'rank': rank, 'addr': '0x%x' % p.address,
                             'name': p.name or 'Unnamed player (%s)' % p.uid,
                             'club': p.club, 'age': age, 'ca': p.ca, 'pa': p.pa,
                             'score': round(score(p), 2)})
            self.boards[key] = (rows, {r['addr']: r for r in rows})
        return self.boards[key]

    def summary(self, player, slot, tactical=True, model="matchlab"):
        rows, by_address = self.board(slot, tactical, model)
        entry = by_address.get('0x%x' % player.address)
        if not entry:
            return None
        rank = entry['rank']
        comparison = rows[1] if rank == 1 and len(rows) > 1 else rows[0] if rank > 1 else None
        return {'rank': rank, 'position': slot[1], 'score': entry['score'], 'population': len(rows),
                'comparison': comparison, 'top10': rows[:10],
                'metric': ('Role fit' if model == 'role' else 'Tactical fit') if tactical else 'Match Lab 13b',
                'scope': ('Loaded save; attacking familiarity 15+; bounded defensive-transition adjustment'
                          if tactical else 'Loaded save; familiarity 15+ in this position; attribute score only')}

    def natural(self, player):
        position, _ = engine.best_position(player)
        return self.summary(player, position_slot(position), tactical=False) if position else None

    def natural_positions(self, player):
        positions = [pos for pos in engine.ratings.POSITION_WEIGHTS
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
