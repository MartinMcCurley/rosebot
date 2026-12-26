"""One ranking policy for the UI and spreadsheet, over the loaded save."""
import anchors
import selection


class Rankings(anchors.Anchors):
    def __init__(self, players, today):
        super().__init__(players)
        self.today = today
        self.boards = {}
        self.role_indexes = {}

    def board(self, slot, tactical=True, model="matchlab"):
        if not tactical:
            slot = position_slot(selection.phases(slot)[0])
            model = "matchlab"
        key = ('slot', self.slot_key(slot, model)) if tactical else ('position', slot[0])
        if key not in self.boards:
            pool = []
            for p in self.players:
                score = selection.eligible_fit(p, slot, threshold=None if tactical else 15, model=model)
                if score is not None:
                    pool.append((p, score))
            pool.sort(key=lambda entry: (-entry[1], -entry[0].ca, entry[0].address))
            leader = pool[0][1] if pool else None
            if model == 'matchlab':
                if tactical:
                    self.slot_leaders[key[1]] = leader
                else:
                    self.position_leaders[slot[0]] = leader
            rows = []
            for rank, (p, score) in enumerate(pool, 1):
                age = None
                if p.dob:
                    age = self.today.year - p.dob.year - (
                        (self.today.month, self.today.day) < (p.dob.month, p.dob.day))
                rows.append({'rank': rank, 'addr': '0x%x' % p.address,
                             'name': p.name or 'Unnamed player (%s)' % p.uid,
                             'club': p.club, 'age': age, 'ca': p.ca, 'pa': p.pa,
                             'score': anchors.scale(score, leader) if model == 'matchlab' else score})
            self.boards[key] = (rows, {r['addr']: r for r in rows})
        return self.boards[key]

    def summary(self, player, slot, tactical=True, model="matchlab"):
        rows, by_address = self.board(slot, tactical, model)
        entry = by_address.get('0x%x' % player.address)
        if not entry:
            return None
        rank = entry['rank']
        comparison = rows[1] if rank == 1 and len(rows) > 1 else rows[0] if rank > 1 else None
        metric = 'Position Meta'
        if tactical:
            if model == 'matchlab':
                metric = 'Role Meta' if selection.role_profile(slot) else 'IP position Meta'
            else:
                metric = 'Role fit' if model == 'role' else 'GRF rating'
        return {'rank': rank, 'position': selection.phases(slot)[0], 'score': entry['score'], 'population': len(rows),
                **({'slot': slot[0], 'role': slot[1]} if tactical else {}),
                'comparison': comparison, 'top10': rows[:10],
                'metric': metric,
                'scope': (f'Loaded save, {metric}, attribute fit and configured foot requirements'
                          if tactical and selection.ignores_familiarity(slot) else
                          f'Loaded save, {metric}, minimum familiarity {selection.familiarity_rule(slot)}'
                          if tactical else f'Loaded save; position minimum {selection.minimum(selection.phases(slot)[0], 15)}/20; attribute score only')}

    def anchored_phases(self, phases):
        return [{**phase, 'striker_meta': self.position_score(phase['striker_meta'], 'ST')}
                if 'striker_meta' in phase else phase for phase in phases]

    def explanation(self, report, slot, model='matchlab'):
        """Express every term of the role/foot arithmetic in the same slot units."""
        if model != 'matchlab' or report is None:
            return report
        leader = self.slot_leader(slot, model)
        result = {**report, 'fit': anchors.scale(report['fit'], leader),
                  'foot_adjustment': anchors.scale(report['foot_adjustment'], leader),
                  'phases': self.anchored_phases(report['phases'])}
        if breakdown := report['role_breakdown']:
            result['role_breakdown'] = {**breakdown, 'role_fit': anchors.scale(breakdown['role_fit'], leader),
                                        'foot_adjustment': result['foot_adjustment'], 'score': result['fit']}
        return result

    def natural(self, player):
        position, _ = self.best(player.raw, player.positions)
        return self.summary(player, position_slot(position), tactical=False) if position else None

    def natural_positions(self, player):
        positions = [pos for pos in selection.matchlab.POSITIONS
                     if player.positions.get(pos, 0) == 20]
        return [s for pos in positions
                if (s := self.summary(player, position_slot(pos), tactical=False))]

    def eligible_slot_score(self, player, slot):
        return self.slot_score(selection.eligible_fit(player, slot), slot)

    def potential_slot_score(self, player, slot, age):
        """Project an eligible player against today's leader in the same slot."""
        return self.slot_score(selection.potential_fit(player, slot, age), slot)

    def role_index(self, slots):
        """Highest current IP Meta per eligible player. Equal scores keep tactic order."""
        key = tuple((s[0], s[1], self.slot_key(s, 'matchlab')) for s in slots)
        if key not in self.role_indexes:
            best = {}
            for slot in slots:
                board, _ = self.board(slot)
                for entry in board:
                    score, addr = entry['score'], entry['addr']
                    if score is not None and (addr not in best or score > best[addr][1]):
                        best[addr] = (slot, score)
            self.role_indexes[key] = best
        return self.role_indexes[key]


def position_slot(position):
    return (position, position, position, [position])


def for_rose(rose):
    cached = getattr(rose, '_world_rankings', None)
    stamp = getattr(rose, 'loaded_at', None)
    if cached is None or cached.players is not rose.players or cached.today != rose.today() or cached.snapshot != stamp:
        cached = rose._world_rankings = Rankings(rose.players, rose.today())
        cached.snapshot = stamp
    return cached
