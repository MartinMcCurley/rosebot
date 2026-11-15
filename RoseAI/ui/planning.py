"""A single provisional transfer ledger; never executes a transfer."""
import math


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
