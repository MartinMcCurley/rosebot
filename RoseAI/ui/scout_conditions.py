"""Bounded numeric rule groups for the scouting database's displayed values."""
import json
from dataclasses import dataclass


FIELD_LIMITS = {'age': 120, 'ca': 200, 'pa': 200, 'headroom': 200,
                'value': 10**12, 'wage': 10**9, 'height_cm': 65534,
                'reputation_current': 10000, 'reputation_home': 10000, 'reputation_world': 10000}
MAX_GROUPS = 8
MAX_RULES = 48


@dataclass(frozen=True)
class Rule:
    field: str
    minimum: int
    maximum: int
    attribute: bool


@dataclass(frozen=True)
class Group:
    required: int
    rules: tuple

    def matches(self, player, row, attribute_value):
        matched = 0
        remaining = len(self.rules)
        for rule in self.rules:
            value = attribute_value(player, rule.field) if rule.attribute else row[rule.field]
            if value is not None and rule.minimum <= value <= rule.maximum:
                matched += 1
                if matched >= self.required:
                    return True
            remaining -= 1
            if matched + remaining < self.required:
                return False
        return False


@dataclass(frozen=True)
class Conditions:
    mode: str
    groups: tuple

    def matches(self, player, row, attribute_value):
        combine = all if self.mode == 'all' else any
        return combine(group.matches(player, row, attribute_value) for group in self.groups)


def parse(encoded, attributes):
    if encoded == '' or encoded is None:
        return None
    if not isinstance(encoded, str) or len(encoded) > 8192:
        raise ValueError('Filter groups exceed the permitted size.')
    try:
        data = json.loads(encoded)
    except (ValueError, RecursionError):
        raise ValueError('Filter groups must be valid JSON.') from None
    if (not isinstance(data, dict) or set(data) != {'mode', 'groups'}
            or data['mode'] not in ('all', 'any') or not isinstance(data['groups'], list)
            or not 1 <= len(data['groups']) <= MAX_GROUPS):
        raise ValueError(f'Choose all or any of 1–{MAX_GROUPS} filter groups.')

    groups = []
    total = 0
    for item in data['groups']:
        if not isinstance(item, dict):
            raise ValueError('Invalid filter group.')
        mode = item.get('mode')
        keys = {'mode', 'rules', 'count'} if mode == 'at_least' else {'mode', 'rules'}
        if set(item) != keys or mode not in ('all', 'any', 'at_least'):
            raise ValueError('Choose all, any or at least for each group.')
        rows = item['rules']
        if not isinstance(rows, list) or not rows:
            raise ValueError('Each group needs at least one condition.')
        total += len(rows)
        if total > MAX_RULES:
            raise ValueError(f'Choose up to {MAX_RULES} grouped conditions.')
        required = item['count'] if mode == 'at_least' else (len(rows) if mode == 'all' else 1)
        if type(required) is not int or not 1 <= required <= len(rows):
            raise ValueError('The required number of matches must be between one and the group size.')
        rules = []
        fields = set()
        for rule in rows:
            if not isinstance(rule, dict) or set(rule) not in (
                    {'field', 'min'}, {'field', 'max'}, {'field', 'min', 'max'}):
                raise ValueError('Each condition needs a field and a minimum or maximum.')
            field = rule['field']
            if not isinstance(field, str) or field not in attributes and field not in FIELD_LIMITS:
                raise ValueError('Unknown grouped filter field.')
            if field in fields:
                raise ValueError('Choose each field once per group.')
            fields.add(field)
            attribute = field not in FIELD_LIMITS
            low, high = (1, 20) if attribute else (0, FIELD_LIMITS[field])
            minimum, maximum = rule.get('min', low), rule.get('max', high)
            if (type(minimum) is not int or type(maximum) is not int
                    or not low <= minimum <= maximum <= high):
                raise ValueError(f'{field} needs an ordered range of whole numbers from {low} to {high}.')
            rules.append(Rule(field, minimum, maximum, attribute))
        groups.append(Group(required, tuple(rules)))
    return Conditions(data['mode'], tuple(groups))
