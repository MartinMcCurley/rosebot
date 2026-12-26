"""Spreadsheet-safe exports of the active Player Search view."""
import csv
import io
import re

LABELS = {'name':'Player', 'role_gain':'Role gain vs reference', 'similarity':'Similarity',
          'height_cm':'Height (cm)', 'reputation_current':'Current reputation', 'reputation_home':'Home reputation',
          'reputation_world':'World reputation', 'nationality_code':'Primary nationality', 'stronger_foot':'Stronger foot',
          'loan_status':'Managed-club loan',
          'role_slot':'Tactical slot', 'role_name':'Role', 'role_meta':'Role Meta',
          'potential_role_meta':'Potential Role Meta', 'meta':'Position Meta',
          'potential_meta':'Potential Position Meta', 'world':'Position world rank',
          'age':'Age', 'ca':'CA', 'pa':'PA', 'headroom':'PA − CA', 'pos':'Positions',
          'club':'Club', 'value':'Value', 'asking_price':'Asking price', 'wage':'Wage / week',
          'expiry':'Contract expiry', 'scout_rating':'Scout rating',
          'recruitment_score':'Recruitment score', 'commitment':'Commitment'}


def columns(query, attributes):
    fields = query.get('csv_columns', '').split(',')
    if (not fields or 'name' not in fields or len(set(fields)) != len(fields)
            or any(f not in LABELS and f not in attributes for f in fields)
            or sum(f in attributes for f in fields) > 12):
        raise ValueError('Select valid, distinct Search columns including Player and up to 12 attributes.')
    return fields


def literal(value):
    if isinstance(value, str) and (value.startswith(('\t','\r','\n'))
                                   or re.match(r'^[\s\x00-\x1f\ufeff]*[=+@＝＋－＠-]', value)):
        return "'" + value
    return value


def encode(fields, rows, years, replacement=False, hidden=()):
    labels = {**LABELS, 'commitment':f'{years:g}-year commitment',
              'similarity':'Role similarity' if replacement else 'Similarity'}
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow([labels.get(f) or re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', f)
                     + (' (hidden)' if f in hidden else '') for f in fields])
    for row in rows:
        writer.writerow([literal(row.get(f)) for f in fields])
    return output.getvalue().encode('utf-8-sig')
