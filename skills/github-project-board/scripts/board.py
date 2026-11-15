"""Inspect or explicitly update MartinMcCurley's Projects v2 board 3."""
import argparse
import datetime as dt
import json
import math
import subprocess
from urllib.parse import urlparse

OWNER, NUMBER = 'MartinMcCurley', '3'
EDITABLE = {'Status', 'Priority', 'Size', 'Estimate', 'Start date', 'Target date'}


def gh(*args, payload=None):
    result = subprocess.run(['gh', *args], input=json.dumps(payload) if payload is not None else None,
                            capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'GitHub CLI request failed.')
    return json.loads(result.stdout) if result.stdout.strip() else None


def listing(kind, key):
    limit = 200
    while True:
        data = gh('project', kind, NUMBER, '--owner', OWNER, '--limit', str(limit), '--format', 'json')
        if len(data[key]) >= data['totalCount']:
            return data[key]
        if limit >= data['totalCount'] or data['totalCount'] > 10000:
            raise RuntimeError('Incomplete board listing. Use GraphQL cursor pagination before changing items.')
        limit = data['totalCount']


def inspect():
    meta = gh('project', 'view', NUMBER, '--owner', OWNER, '--format', 'json')
    if meta['owner']['login'] != OWNER or str(meta['number']) != NUMBER:
        raise RuntimeError('Unexpected project identity.')
    return {'project': meta, 'fields': listing('field-list', 'fields'), 'items': listing('item-list', 'items')}


def one(items, predicate, label):
    found = [item for item in items if predicate(item)]
    if len(found) != 1:
        raise ValueError(f'Expected exactly one {label}; found {len(found)}.')
    return found[0]


def datatype(field_id):
    query = 'query($id:ID!){node(id:$id){... on ProjectV2Field {dataType}}}'
    data = gh('api', 'graphql', '--input', '-', payload={'query': query, 'variables': {'id': field_id}})
    if data.get('errors'):
        raise RuntimeError('GitHub could not resolve the field type.')
    return data['data']['node'].get('dataType')


def field_values(item_id):
    query = '''query($id:ID!){node(id:$id){... on ProjectV2Item {fieldValues(first:100){pageInfo{hasNextPage} nodes{
      ... on ProjectV2ItemFieldSingleSelectValue {name field{... on ProjectV2SingleSelectField{id}}}
      ... on ProjectV2ItemFieldNumberValue {number field{... on ProjectV2Field{id}}}
      ... on ProjectV2ItemFieldDateValue {date field{... on ProjectV2Field{id}}}
    }}}}}'''
    data = gh('api', 'graphql', '--input', '-', payload={'query': query, 'variables': {'id': item_id}})
    if data.get('errors') or not data.get('data', {}).get('node'):
        raise RuntimeError('Could not verify project item fields.')
    values = data['data']['node']['fieldValues']
    if values['pageInfo']['hasNextPage']:
        raise RuntimeError('Field verification needs pagination.')
    return {n['field']['id']: n.get('name', n.get('number', n.get('date'))) for n in values['nodes'] if n.get('field')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('inspect')
    add = sub.add_parser('add'); add.add_argument('url')
    for verb in ('set', 'clear'):
        edit = sub.add_parser(verb); edit.add_argument('item_id'); edit.add_argument('field', choices=sorted(EDITABLE))
        if verb == 'set': edit.add_argument('value')
    args = parser.parse_args()
    data = inspect()
    if args.action == 'inspect':
        print(json.dumps(data, indent=2)); return
    if args.action == 'add':
        parts = urlparse(args.url)
        pieces = parts.path.strip('/').split('/')
        if parts.scheme != 'https' or parts.netloc != 'github.com' or parts.query or parts.fragment or len(pieces) != 4 or pieces[2] not in ('issues', 'pull') or not pieces[3].isdigit():
            parser.error('Use a canonical https://github.com/owner/repo/issues/N or /pull/N URL.')
        existing = [i for i in data['items'] if i.get('content', {}).get('url') == args.url]
        if existing:
            print(json.dumps({'existing': True, 'item': one(existing, lambda _: True, 'existing item')})); return
        gh('project', 'item-add', NUMBER, '--owner', OWNER, '--url', args.url, '--format', 'json')
        added = one(listing('item-list', 'items'), lambda i: i.get('content', {}).get('url') == args.url, 'added item')
        print(json.dumps({'verified': True, 'item': added})); return
    item = one(data['items'], lambda i: i['id'] == args.item_id, 'item on this board')
    field = one(data['fields'], lambda f: f['name'] == args.field, 'field')
    command = ['project', 'item-edit', '--project-id', data['project']['id'], '--id', item['id'], '--field-id', field['id']]
    expected = None
    if args.action == 'clear':
        command.append('--clear')
    elif field.get('options'):
        option = one(field['options'], lambda o: o['name'] == args.value, 'field option')
        command += ['--single-select-option-id', option['id']]; expected = option['name']
    else:
        kind = datatype(field['id'])
        if kind == 'DATE':
            date = dt.date.fromisoformat(args.value)
            if date.isoformat() != args.value: parser.error('Dates must use YYYY-MM-DD.')
            command += ['--date', args.value]; expected = args.value
        elif kind == 'NUMBER':
            expected = float(args.value)
            if not math.isfinite(expected): parser.error('Enter a finite numeric estimate.')
            command += ['--number', str(expected)]
        else:
            raise ValueError(f'Unsupported field type {kind}; inspect the schema before proceeding.')
    gh(*command)
    actual = field_values(item['id']).get(field['id'])
    if actual != expected:
        raise RuntimeError(f'Write sent, but verification found {actual!r}, expected {expected!r}. Inspect before retrying.')
    print(json.dumps({'verified': True, 'item': item['id'], 'field': field['name'], 'value': actual,
                      'project': data['project']['url']}))


if __name__ == '__main__':
    main()
