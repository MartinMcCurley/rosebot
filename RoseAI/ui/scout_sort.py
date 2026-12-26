"""Sort the complete search result with independent directions and missing values last."""
import json


def keys(query, allowed):
    primary = query.get('sort', 'meta')
    direction = query.get('direction', 'desc')
    if primary not in allowed:
        raise ValueError('Unknown sort column.')
    if direction not in ('asc', 'desc'):
        raise ValueError('Sort direction must be asc or desc.')
    result = [(primary, direction)]
    encoded = query.get('then_sort', '')
    if not encoded:
        return result
    if not isinstance(encoded, str) or len(encoded) > 512:
        raise ValueError('Choose up to two additional sort columns.')
    try:
        secondary = json.loads(encoded)
    except (ValueError, RecursionError):
        raise ValueError('Invalid additional sort columns.') from None
    if not isinstance(secondary, list) or len(secondary) > 2:
        raise ValueError('Choose up to two additional sort columns.')
    seen = {primary}
    for spec in secondary:
        if not isinstance(spec, dict) or set(spec) != {'field', 'direction'}:
            raise ValueError('Each sort needs a field and a direction.')
        field, direction = spec['field'], spec['direction']
        if not isinstance(field, str) or field not in allowed or field in seen:
            raise ValueError('Choose distinct, known sort columns.')
        if direction not in ('asc', 'desc'):
            raise ValueError('Sort direction must be asc or desc.')
        result.append((field, direction))
        seen.add(field)
    return result


def order(rows, keys):
    rows.sort(key=lambda row: row['address'])
    for field, direction in reversed(keys):
        known, missing = [], []
        for row in rows:
            (known if row.get(field) is not None else missing).append(row)

        def value(row):
            item = row[field]
            return item.casefold() if isinstance(item, str) else item

        known.sort(key=value, reverse=direction == 'desc')
        rows = known + missing
    return rows
