"""Read the manager's completed Staff Recruitment list on supported FM27 builds."""
from collections import Counter
import heapq
import struct
import uuid

import fm26
from fm_pool import search_session
from rosters import _vector
from staff import bounded


# In both staff-only and player/staff records the staff block immediately
# precedes the PERSON subobject. These attribute offsets are relative to it.
SCALED_ATTRIBUTES = {
    'Determination': 29, 'Judging ability': 44, 'Judging potential': 45,
    'People management': 46, 'Motivating': 47, 'Physiotherapy': 48,
    'Tactical knowledge': 49, 'Attacking': 50, 'Defending': 51, 'Fitness': 52,
    'Possession': 53, 'Technical': 54, 'Tactical': 55, 'Data analysis': 60,
    'Sports science': 63, 'Negotiating': 65, 'Judging staff': 66, 'Set pieces': 67,
}
CONTRACT_JOBS = {
    2: 'Coach', 4: 'Chairman', 6: 'Director', 8: 'Managing director',
    10: 'Director of football', 12: 'Physiotherapist', 14: 'Scout', 16: 'Manager',
    20: 'Assistant manager', 22: 'Set piece coach', 26: 'Fitness coach', 34: 'Goalkeeping coach',
    38: 'Club doctor', 40: 'Head of sports science', 44: 'Chief scout', 46: 'Doctor',
    48: 'Sports scientist', 50: 'Head physiotherapist', 58: 'Recruitment analyst',
    60: 'Performance analyst', 62: 'Head of performance analysis',
    64: 'Head of youth development', 66: 'Owner', 70: 'President',
    86: 'Loan manager', 88: 'Technical director',
}


PERSON_IN_BLOCK = 256
ABILITY_IN_BLOCK = 218
UID_IN_PERSON = 12
SEARCH_KEY_IN_PERSON = 8
# The human manager's PERSON subobject is farther from the staff attributes in FM27.
HUMAN_PERSON_IN_BLOCK = 0x440
SQUAD_LABELS = {(0, 100): 'First team', (0x10A, 21): 'U21',
                (0x10B, 19): 'U19', (0x10C, 18): 'U18'}


def staff_attributes(block):
    attributes = {key: fm26.to_displayed(block[off]) if 1 <= block[off] <= 100 else None
                  for key, off in SCALED_ATTRIBUTES.items()}
    attributes['Authority'] = bounded(block[0x14], 1, 20)
    attributes['Working with youngsters'] = bounded(block[28], 1, 20)
    return attributes


def staff_search_people(rose, tables, keys):
    """Resolve this search's (database index, UID) pairs across both staff types."""
    if not keys:
        return {}
    import engine

    handle = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, rose.pid)
    if not handle:
        raise ValueError('Football Manager is unavailable.')
    try:
        def match(chunk, index, base):
            start = index + SEARCH_KEY_IN_PERSON
            key = chunk[start:start + 8]
            if len(key) != 8:
                key = rose._read(handle, base + start, 8)
            if key in keys:
                return key, base + index

        needles = {table: (struct.pack('<Q', table), 8, match) for table in tables}
        matches = rose._sweep(handle, needles)
    finally:
        engine.k32.CloseHandle(handle)
    people = {}
    for records in matches.values():
        for key, person in records:
            if key in people:
                raise ValueError('Two FM staff records match the same search result. Refresh Staff Recruitment and retry.')
            people[key] = person
    if people.keys() != keys:
        raise ValueError('A staff search result could not be matched. Refresh Staff Recruitment and retry.')
    return people


def staff_row(read, person, tables, today):
    block = read(person - PERSON_IN_BLOCK, PERSON_IN_BLOCK + 176)
    if len(block) != 432 or struct.unpack_from('<Q', block, PERSON_IN_BLOCK)[0] not in tables:
        raise ValueError('The FM staff record changed. Reapply the Staff Recruitment filters and retry.')
    uid = struct.unpack_from('<I', block, PERSON_IN_BLOCK + UID_IN_PERSON)[0]
    first, last, common = (fm26.read_name(read, person + off) for off in (80, 88, 96))
    name = common or ' '.join(part for part in (first, last) if part)
    dob = fm26.decode_dob(struct.unpack_from('<I', block, 256 + 136)[0])
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day)) if dob else None
    nation = struct.unpack_from('<Q', block, 256 + 104)[0]
    attributes = staff_attributes(block)
    attributes['Adaptability'] = bounded(block[256 + 112], 1, 20)
    ca, pa = struct.unpack_from('<HH', block, ABILITY_IN_BLOCK)
    contract = struct.unpack_from('<Q', block, 256 + fm26.OFF_M_CONTRACT)[0]
    club, job, wage, expires = '', '', None, None
    squad = None
    if contract:
        data = read(contract, fm26.OFF_C_EXPIRY + 4)
        if len(data) != fm26.OFF_C_EXPIRY + 4:
            raise ValueError('FM changed a staff contract. Load the staff list again.')
        team = struct.unpack_from('<Q', data, fm26.OFF_C_TEAM)[0]
        if team:
            club_ptr = int.from_bytes(read(team + fm26.OFF_T_CLUB, 8), 'little')
            club = (fm26.read_name(read, club_ptr + fm26.OFF_CL_NAME) if club_ptr else None) or 'Unknown'
            if club_ptr:
                classification = read(team + 0x28, 5)
                if len(classification) == 5:
                    squad = SQUAD_LABELS.get(struct.unpack('<IB', classification))
        job = CONTRACT_JOBS.get(data[38], '')
        wage = bounded(struct.unpack_from('<I', data, fm26.OFF_C_WAGE)[0], 0, 100000000)
        expires = fm26.decode_dob(struct.unpack_from('<I', data, fm26.OFF_C_EXPIRY)[0])
    return {'id': str(uid), 'name': name or f'Staff #{uid}', 'club': club, 'job': job, 'squad': squad,
            'age': bounded(age, 14, 100), 'ca': bounded(ca, 1, 200), 'pa': bounded(pa, 1, 200),
            'attributes': attributes, 'nationality': (fm26.read_text(read, nation + fm26.OFF_N_NAME)
                                                       if nation else '') or '',
            'wage': wage, 'expires': expires.isoformat() if expires else None}


def club_staff_roster(rose, team, manager, *, all_departments=False):
    """Read current club membership and verify employment across all its squads."""
    import builds

    build = rose.build
    if not build or build.club_coaching_offset is None:
        raise ValueError('Live coaching rosters are unavailable on this FM build.')
    read = rose.read_at
    changed = 'The club staff roster changed during the read. Reload staff.'

    def pointer(address):
        raw = read(address, 8)
        if len(raw) != 8:
            raise ValueError(changed)
        return int.from_bytes(raw, 'little')

    today = builds.read_game_date(read, rose.module_base, build)
    if today is None:
        raise ValueError('The save date is unavailable. Read the game again.')
    club = pointer(team + fm26.OFF_T_CLUB)
    teams_address = club + build.roster_offsets[0]
    teams = _vector(read, teams_address, 256)
    if team not in teams or any(pointer(t + fm26.OFF_T_CLUB) != club for t in teams):
        raise ValueError(changed)
    def listed_members():
        members = _vector(read, club + build.club_coaching_offset, 4096)
        if all_departments:
            if not build.club_directory_offsets:
                raise ValueError('The live club staff directory is unavailable on this FM build.')
            medical, recruitment, board_offset, director_offset = build.club_directory_offsets
            for offset in (medical, recruitment):
                members |= _vector(read, club + offset, 4096)
            board = pointer(club + board_offset)
            if board:
                members |= _vector(read, board, 1024)
            director = pointer(club + director_offset)
            if director:
                members |= {director}
        return members

    members = listed_members()
    tables = {rose.module_base + off for off in build.staff_person_vtables}
    rows = {}
    employment = {}
    for block in sorted(members):
        person = block + PERSON_IN_BLOCK
        if pointer(person) not in tables and pointer(block) == rose.module_base + build.player_staff_vtable:
            person = block + 896  # Player/coach PERSON location, also used by the player reader.
        if pointer(person) not in tables:
            raise ValueError('An unfamiliar club staff record was found. Read the game again.')
        contract = pointer(person + fm26.OFF_M_CONTRACT)
        if not contract or pointer(contract + 8) != person:
            raise ValueError(changed)
        employer = pointer(contract + fm26.OFF_C_TEAM)
        if employer not in teams:
            continue
        row = staff_row(read, person, tables, today)
        if row['id'] in rows:
            raise ValueError(changed)
        row['squad'] = 'First team' if employer == team else row['squad'] or 'Other squad'
        employment[person] = (contract, employer)
        rows[row['id']] = row

    # FM stores the human manager separately from its hired coaching department.
    person = int(manager['addr'], 16)
    contract = pointer(person + fm26.OFF_M_CONTRACT)
    uid = read(person + UID_IN_PERSON, 4)
    if (len(uid) != 4 or not any(uid) or not contract or pointer(contract + 8) != person
            or pointer(contract + fm26.OFF_C_TEAM) != team):
        raise ValueError(changed)
    uid = str(int.from_bytes(uid, 'little'))
    if pointer(person) != rose.module_base + build.manager_vtable:
        raise ValueError(changed)
    manager_block = read(person - HUMAN_PERSON_IN_BLOCK, PERSON_IN_BLOCK)
    if len(manager_block) != PERSON_IN_BLOCK:
        raise ValueError(changed)
    club_name = (fm26.read_club_display_name(read, club) or manager.get('club') or '').rstrip('\0')
    for row in rows.values():
        row['club'] = club_name
    rows[uid] = {'id': uid, 'name': manager['name'], 'job': 'Manager', 'club': club_name,
                 'human': True, 'squad': 'First team', 'attributes': staff_attributes(manager_block), 'nationality': '',
                 'age': None, 'ca': None, 'pa': None, 'expires': None, 'wage': None}
    employment[person] = (contract, team)
    if (members != listed_members() or teams != _vector(read, teams_address, 256)
            or any(pointer(p + fm26.OFF_M_CONTRACT) != c or pointer(c + fm26.OFF_C_TEAM) != t
                   for p, (c, t) in employment.items())
            or today != builds.read_game_date(read, rose.module_base, build)):
        raise ValueError(changed)
    return {'date': today.isoformat(), 'rows': list(rows.values()), 'default_club': club_name,
            'source': {'name': 'Live club staff contracts', 'date': today.isoformat(),
                       'live': True, 'currency': '£'}}


def world_leaders(rose, limit):
    """Rank registered FM staff/person types without requiring a recruitment screen."""
    import builds
    import engine

    if not rose.build or not rose.build.staff_person_vtables:
        raise ValueError('World staff reading is unavailable on this game build.')
    tables = {rose.module_base + rva for rva in rose.build.staff_person_vtables}
    handle = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, rose.pid)
    if not handle:
        raise ValueError('Football Manager is unavailable.')
    try:
        def read(address, size):
            return rose._read(handle, address, size)

        def staff_header(chunk, index, base):
            # Read only the known CA/PA, PERSON vtable and UID until the leaders
            # are selected. Headers crossing a sweep chunk need a separate read.
            before = PERSON_IN_BLOCK - ABILITY_IN_BLOCK
            end = UID_IN_PERSON + 4
            address = base + index
            if index < before or index + end > len(chunk):
                chunk = read(address - before, before + end)
                if len(chunk) != before + end:
                    raise ValueError('A staff record became unavailable during the world read.')
                index = before
            ca, pa = struct.unpack_from('<HH', chunk, index - before)
            uid, = struct.unpack_from('<I', chunk, index + UID_IN_PERSON)
            return (uid, ca, bounded(pa, 1, 200), address) if uid else None

        today = rose.game_date
        if builds.read_game_date(read, rose.module_base, rose.build) != today:
            raise ValueError('FM advanced before the staff snapshot.')
        needles = {table: (struct.pack('<Q', table), 8, staff_header) for table in tables}
        result = rose._sweep(handle, needles)
        headers = [row for matches in result.values() for row in matches]
        if not headers:
            raise ValueError('No verified staff records in the loaded world.')
        counts = Counter(row[0] for row in headers)
        eligible = (row for row in headers if counts[row[0]] == 1 and 1 <= row[1] <= 200)
        top = heapq.nsmallest(limit, eligible, key=lambda r: (-r[1], -(r[2] or 0), r[0]))
        if not top:
            raise ValueError('No uniquely identified staff with valid current ability.')
        rows = []
        for uid, ca, pa, address in top:
            row = staff_row(read, address, tables, today)
            if (row['id'], row['ca'], row['pa']) != (str(uid), ca, pa):
                raise ValueError('Staff records changed during the world read.')
            rows.append(row)
        if builds.read_game_date(read, rose.module_base, rose.build) != today:
            raise ValueError('FM advanced during the staff snapshot.')
        return {'rows': rows, 'population': len(headers),
                'ambiguous': sum(n for n in counts.values() if n > 1),
                'source': {'name': 'FM world staff records', 'date': today.isoformat()}}
    finally:
        engine.k32.CloseHandle(handle)


class StaffPool:
    def __init__(self):
        self.token = self.snapshot = self.data = None

    def load(self, rose, team):
        if not rose.build or not rose.build.staff_person_vtables:
            raise ValueError('This FM build does not support live staff lists.')
        tables = {rose.module_base + rva for rva in rose.build.staff_person_vtables}
        today = rose.today()
        with search_session(rose, team, 'Staff Recruitment') as (read, session, _):
            entries = _vector(read, session + 16, 1_000_000)
            offset = rose.build.staff_search_key_offset
            identities = {}
            for entry in entries:
                address = entry + (offset or 0)
                identity = read(address, 8)
                if len(identity) != 8 or not any(identity):
                    raise ValueError('FM is updating its staff search. Retry when the results finish loading.')
                identities[address] = identity
            keys = set(identities.values())
            if offset is None:
                people = {key: int.from_bytes(key, 'little') for key in keys}
            else:
                people = staff_search_people(rose, tables, keys)
            rows = {person: staff_row(read, person, tables, today) for person in people.values()}
            for person in getattr(rose, 'human_managers', ()):
                if person in rows:
                    rows[person]['human'] = True
            if (_vector(read, session + 16, 1_000_000) != entries or
                    any(read(address, 8) != key for address, key in identities.items()) or
                    (offset is not None and any(read(person + SEARCH_KEY_IN_PERSON, 8) != key
                                                for key, person in people.items())) or
                    any(read(person + 12, 4) != struct.pack('<I', int(row['id'])) for person, row in rows.items())):
                raise ValueError('FM changed the results during loading. Load the staff list again.')
            club_ptr = int.from_bytes(read(team + fm26.OFF_T_CLUB, 8), 'little')
            own_club = fm26.read_name(read, club_ptr + fm26.OFF_CL_NAME) if club_ptr else ''
        data = {'rows': [rows[person] for person in sorted(rows)], 'default_club': own_club or '',
                     'source': {'name': 'FM Staff Recruitment', 'date': today.isoformat(), 'live': True,
                                'currency': '£', 'note': 'Imported from the filtered Staff Recruitment results in your FM save.'}}
        if self.snapshot != rose.loaded_at or self.data != data:
            self.token, self.snapshot, self.data = uuid.uuid4().hex, rose.loaded_at, data
        return {'pool': self.token, 'count': len(rows), 'total': len(entries)}

    def resolve(self, token, snapshot):
        if not self.token or token != self.token or self.snapshot != snapshot:
            raise ValueError('The staff list has changed. Load it again with Ctrl+L.')
        return self.data
