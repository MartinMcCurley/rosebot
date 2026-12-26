"""Current club finances in GBP. The compact finance class has a different layout."""
import fm26


def read_finances(read, club, build, module_base, *, managed=False):
    full_class = getattr(build, 'full_finance_vtable', None)
    if build is None or not club or (not full_class and not managed):
        return None
    pointer = read(club + fm26.OFF_CL_FINANCE, 8)
    address = int.from_bytes(pointer, 'little')
    if len(pointer) != 8 or not 0x10000 <= address < 0x800000000000:
        return None
    if full_class:
        # Other clubs can have a 56-byte compact record. Reading beyond it
        # could turn an unrelated object into apparently plausible budgets.
        if read(address, 8) != (module_base + full_class).to_bytes(8, 'little'):
            return None
    blob = read(address, fm26.FINANCE_SPAN)
    if len(blob) != fm26.FINANCE_SPAN:
        return None
    def amount(offset):
        return int.from_bytes(blob[offset:offset+4], 'little', signed=True)
    transfer, original, cap, spend = build.finance_offsets
    ceiling, committed = amount(cap), amount(spend)
    result = dict(transfer_budget=amount(transfer), transfer_budget_original=amount(original),
                  wage_ceiling=ceiling if ceiling >= 0 else None,
                  wage_committed=committed if committed >= 0 else None,
                  wage_headroom=ceiling-committed if min(ceiling, committed) >= 0 else None)
    if full_class:
        result['bank_balance'] = amount(0x0c)
        index = build.corporate_facilities_offset
        if index is not None and 0 <= blob[index] <= 20:
            result['corporate_facilities'] = blob[index]
    return result
