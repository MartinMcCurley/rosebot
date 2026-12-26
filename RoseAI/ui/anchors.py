"""Meta benchmarks for one immutable loaded world. Both ratings share today's leader."""
import matchlab
import selection

SCALE_ID = 'world-best-99-v1'


def scale(value, leader):
    if value is None or leader is None or leader <= 0:
        return None
    return (value / leader) * 99


class Anchors:
    def __init__(self, players):
        self.players = players
        self.position_leaders = {}
        self.slot_leaders = {}

    def position_leader(self, position):
        if position not in matchlab.POSITIONS:
            return None
        if position not in self.position_leaders:
            minimum = selection.minimum(position, 15)
            self.position_leaders[position] = max(
                (value for p in self.players if p.positions.get(position, 0) >= minimum
                 and (value := matchlab.score(p.raw, position)) is not None), default=None)
        return self.position_leaders[position]

    def position_score(self, value, position):
        return scale(value, self.position_leader(position)) if value is not None else None

    def best(self, raw, positions):
        return matchlab.best(raw, positions, scale_score=self.position_score)

    @staticmethod
    def slot_key(slot, model):
        role = selection.role_profile(slot) if model == 'matchlab' else None
        return (selection.MINIMUM, model, selection.phases(slot), selection.required_foot(slot),
                selection.preferred_foot(slot), selection.minimum_oop_familiarity(slot),
                selection.minimum_with_natural_partner(slot), role, selection.ignores_familiarity(slot), selection.uses_fm_weights(slot),
                tuple(slot[1:3]) if model == 'role' else ())

    def slot_leader(self, slot, model='matchlab'):
        key = self.slot_key(slot, model)
        if key not in self.slot_leaders:
            self.slot_leaders[key] = max(
                (value for p in self.players
                 if (value := selection.eligible_fit(p, slot, model=model)) is not None), default=None)
        return self.slot_leaders[key]

    def slot_score(self, value, slot, model='matchlab'):
        # The historical GRF and role-rating models each have their own declared scale.
        if value is None or model != 'matchlab':
            return value
        return scale(value, self.slot_leader(slot, model))
