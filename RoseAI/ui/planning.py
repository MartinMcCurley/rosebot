"""A single provisional transfer ledger; never executes a transfer."""
import hashlib
import json
import math
from collections import OrderedDict

import manager
import selection


def evaluate(entries, budget, include_sales=False, reserve=0):
    if not isinstance(entries, list) or len(entries) > 100:
        raise ValueError('A plan supports at most 100 moves.')
    def amount(value):
        if value is None:
            return None
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or value > 1e12:
            raise ValueError('Plan amounts must be finite, non-negative numbers.')
        return value
    reserve = amount(reserve)
    if reserve is None:
        raise ValueError('Enter a contingency reserve.')
    incoming_fees = outgoing_fees = incoming_wage = outgoing_wage = 0
    unknown, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict) or entry.get('kind') not in ('buy', 'sell', 'loan-in', 'loan-out'):
            raise ValueError('Invalid planned move.')
        key = entry.get('key')
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError('A player can appear only once in a transfer plan.')
        seen.add(key)
        fee, wage = amount(entry.get('fee')), amount(entry.get('wage'))
        incoming = entry['kind'] in ('buy', 'loan-in')
        if incoming or include_sales:
            if fee is None or wage is None:
                unknown.append(entry.get('name', key))
        if incoming:
            incoming_fees += fee or 0
            incoming_wage += wage or 0
        else:
            outgoing_fees += fee or 0
            outgoing_wage += wage or 0
    fee_budget = budget.get('transfer_budget') if budget else None
    wage_budget = budget.get('wage_headroom') if budget else None
    remaining_fee = None if fee_budget is None else fee_budget - incoming_fees - reserve + (outgoing_fees if include_sales else 0)
    remaining_wage = None if wage_budget is None else wage_budget - incoming_wage + (outgoing_wage if include_sales else 0)
    known = remaining_fee is not None and remaining_wage is not None and not unknown
    return {'fees': incoming_fees, 'wages': incoming_wage, 'proceeds': outgoing_fees,
            'wage_release': outgoing_wage, 'remaining_fee': remaining_fee, 'remaining_wage': remaining_wage,
            'unknown': unknown, 'conditional': bool(include_sales and any(e['kind'] in ('sell', 'loan-out') for e in entries)),
            'status': 'unknown' if not known else 'over budget' if min(remaining_fee, remaining_wage) < 0 else 'within budget',
            'note': 'Planning estimate only. Fees, wage demands, loan shares, bonuses and availability must be checked in FM.'}


class WindowPreviews:
    """Keep the exact, already-read roster, tactic and benchmarks used on the board."""

    def __init__(self):
        self.contexts = OrderedDict()
        self.population = None
        self.stamp = None
        self.identities = None

    def register(self, scope, stamp, players, ranks, analysis):
        if players is not self.population or self.stamp != stamp:
            self.contexts.clear()
            self.identities = None
            self.population, self.stamp = players, stamp
        shape, controls = analysis['analysis_shape'], analysis['controls']
        signature = [scope, stamp, analysis['team'], shape, controls, selection.MINIMUM]
        token = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        if token not in self.contexts:
            addresses = {int(p['addr'], 16) for p in analysis['squad']}
            members = {int(p['addr'],16): p.get('loan_direction') for p in analysis.get('club_squad', analysis['squad'])}
            before = {}
            for row in analysis['shape']:
                choices = [None if not p else {k: p[k] for k in ('key', 'name', 'meta')}
                           for p in row['choices'][:2]]
                before[row['slot']] = dict(starter=choices[0], backup=choices[1], covered=row['cover_ok'])
            self.contexts[token] = dict(scope=scope, minimum=selection.MINIMUM, shape=shape, controls=controls,
                                        roster=[p for p in players if p.address in addresses],
                                        members=members,
                                        before=before, ranks=ranks, budget=analysis['budget'])
        self.contexts.move_to_end(token)
        if len(self.contexts) > 16:
            self.contexts.popitem(last=False)
        return token

    def evaluate(self, request, scope, stamp, players):
        token = request.get('context')
        context = self.contexts.get(token) if isinstance(token, str) else None
        if (context is None or context['scope'] != scope or stamp != self.stamp
                or players is not self.population or context['minimum'] != selection.MINIMUM):
            raise ValueError('The club analysis has changed. Analyse this club again.')
        entries = request.get('entries', [])
        projected_sales = request.get('include_sales', False)
        if type(projected_sales) is not bool:
            raise ValueError('Choose whether to count departure proceeds.')
        budget = evaluate(entries, context['budget'], projected_sales, request.get('reserve', 0))
        if not entries:
            return dict(budget=budget, preview=None)
        if self.identities is None:
            self.identities = {}
            for p in players:
                key = selection.player_key(p)
                self.identities[key] = None if key in self.identities else p
        moves = tuple((e['kind'], e['key'], str(e.get('name') or 'Unnamed player')) for e in entries)
        if moves != context.get('moves'):
            context['preview'] = preview_depth(context, moves, self.identities)
            context['moves'] = moves
        skipped = set(context['preview']['invalid_loan_moves'])
        if skipped:
            budget = evaluate([e for e in entries if e['key'] not in skipped], context['budget'],
                              projected_sales, request.get('reserve', 0))
        return dict(budget=budget, preview=context['preview'])


def preview_depth(context, moves, identities):
    shape, controls = context['shape'], context['controls']
    roster = {p.address: p for p in context['roster']}
    departed, arrivals, notes = set(), [], []
    invalid_loan_moves = []
    for kind, key, label in moves:
        player = identities.get(key)
        if player is None:
            reason = 'Ambiguous player identity' if key in identities else 'Player missing from this read'
            notes.append(f'{label} · {reason}')
            continue
        incoming = kind in ('buy', 'loan-in')
        direction = context['members'].get(player.address)
        if direction == 'out':
            if kind == 'sell':
                notes.append(f'{label} · Sale of owned player already away on loan. No change to current depth.')
            else:
                notes.append(f'{label} · Already away on loan. Move excluded from squad and budget.')
                invalid_loan_moves.append(key)
            continue
        if direction == 'in' and not incoming:
            notes.append(f'{label} · On loan from another club. Departure excluded from squad and budget.')
            invalid_loan_moves.append(key)
            continue
        if player.address in context['members'] and player.address not in roster:
            if incoming:
                notes.append(f'{label} · Already a club player. Arrival excluded from squad and budget.')
                invalid_loan_moves.append(key)
            else:
                notes.append(f'{label} · Outside the available squad. No change to current depth.')
            continue
        if incoming == (player.address in roster):
            reason = 'Already in the squad' if incoming else 'Outside the current squad'
            notes.append(f'{label} · {reason}')
            continue
        if incoming:
            roster[player.address] = player
            arrivals.append((key, player, label))
        else:
            del roster[player.address]
            departed.add(key)

    # Departures release their own pins. A remaining reserved backup can be
    # promoted if the move would otherwise leave their starter slot vacant.
    pins = {s: k for s, k in controls.get('pins', {}).items() if k not in departed}
    backups = {s: k for s, k in controls.get('backups', {}).items() if k not in departed}
    excluded = set(controls.get('excluded', []))
    if departed:
        while backups:
            starters = selection.assign(roster.values(), shape, pins=pins, excluded=excluded | set(backups.values()))
            vacant = backups.keys() - starters.keys()
            if not vacant:
                break
            for sid in sorted(vacant):
                del backups[sid]
                notes.append(f'{sid} · Backup reservation released for the preview')

    chart, _ = manager.depth_chart(roster.values(), shape=shape, controls=dict(pins=pins, backups=backups, excluded=excluded))
    rows, selected = [], set()
    for slot in shape:
        sid = slot[0]
        picks = []
        for player, fit in chart[sid][:2]:
            key = selection.player_key(player)
            selected.add(key)
            picks.append(dict(key=key, name=player.name, meta=context['ranks'].slot_score(fit, slot)))
        picks.extend([None] * (2 - len(picks)))
        ca = [p.ca for p, _ in chart[sid][:2]]
        after = dict(starter=picks[0], backup=picks[1], covered=len(ca) == 2 and manager.real_cover(*ca))
        rows.append(dict(slot=sid, role=slot[1], before=context['before'][sid], after=after))
    for key, player, label in arrivals:
        if key not in selected:
            eligible = any(selection.eligible(player, slot) for slot in shape)
            reason = 'Outside the XI and backups' if eligible else 'No eligible role with the recorded attributes and familiarity'
            notes.append(f'{label} · {reason}')
    return dict(slots=rows, notes=notes, invalid_loan_moves=invalid_loan_moves)
