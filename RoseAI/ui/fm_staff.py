"""Read the manager's completed Staff Recruitment list on supported FM27 builds."""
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
    20: 'Assistant manager', 26: 'Fitness coach', 34: 'Goalkeeping coach',
    38: 'Club doctor', 40: 'Head of sports science', 44: 'Chief scout', 46: 'Doctor',
    48: 'Sports scientist', 50: 'Head physiotherapist', 58: 'Recruitment analyst',
    60: 'Performance analyst', 62: 'Head of performance analysis',
    64: 'Head of youth development', 66: 'Owner', 70: 'President',
    86: 'Loan manager', 88: 'Technical director',
}


def staff_row(read, person, tables, today):
    block = read(person - 256, 256 + 176)
    if len(block) != 432 or struct.unpack_from('<Q', block, 256)[0] not in tables:
        raise ValueError('The FM staff record changed. Reapply the Staff Recruitment filters and retry.')
    uid = struct.unpack_from('<I', block, 268)[0]
    first, last, common = (fm26.read_name(read, person + off) for off in (80, 88, 96))
    name = common or ' '.join(part for part in (first, last) if part)
    dob = fm26.decode_dob(struct.unpack_from('<I', block, 256 + 136)[0])
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day)) if dob else None
    nation = struct.unpack_from('<Q', block, 256 + 104)[0]
    attributes = {key: fm26.to_displayed(block[off]) if 1 <= block[off] <= 100 else None
                  for key, off in SCALED_ATTRIBUTES.items()}
    attributes['Working with youngsters'] = bounded(block[28], 1, 20)
    attributes['Adaptability'] = bounded(block[256 + 112], 1, 20)
    ca, pa = struct.unpack_from('<HH', block, 218)
    contract = struct.unpack_from('<Q', block, 256 + fm26.OFF_M_CONTRACT)[0]
    club, job, wage, expires = '', '', None, None
    if contract:
        data = read(contract, fm26.OFF_C_EXPIRY + 4)
        if len(data) != fm26.OFF_C_EXPIRY + 4:
            raise ValueError('FM changed a staff contract. Load the staff list again.')
        team = struct.unpack_from('<Q', data, fm26.OFF_C_TEAM)[0]
        if team:
            club_ptr = int.from_bytes(read(team + fm26.OFF_T_CLUB, 8), 'little')
            club = (fm26.read_name(read, club_ptr + fm26.OFF_CL_NAME) if club_ptr else None) or 'Unknown'
        job = CONTRACT_JOBS.get(data[38], '')
        wage = bounded(struct.unpack_from('<I', data, fm26.OFF_C_WAGE)[0], 0, 100000000)
        expires = fm26.decode_dob(struct.unpack_from('<I', data, fm26.OFF_C_EXPIRY)[0])
    return {'id': str(uid), 'name': name or f'Staff #{uid}', 'club': club, 'job': job,
            'age': bounded(age, 14, 100), 'ca': bounded(ca, 1, 200), 'pa': bounded(pa, 1, 200),
            'attributes': attributes, 'nationality': (fm26.read_text(read, nation + fm26.OFF_N_NAME)
                                                       if nation else '') or '',
            'wage': wage, 'expires': expires.isoformat() if expires else None}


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
            rows = {}
            identities = {}
            for entry in entries:
                pointer = read(entry, 8)
                if len(pointer) != 8 or not any(pointer):
                    raise ValueError('FM is updating its staff search. Retry when the results finish loading.')
                person = int.from_bytes(pointer, 'little')
                if person not in rows:
                    rows[person] = staff_row(read, person, tables, today)
                identities[entry] = pointer
            if (_vector(read, session + 16, 1_000_000) != entries or
                    any(read(entry, 8) != pointer for entry, pointer in identities.items()) or
                    any(read(person + 12, 4) != struct.pack('<I', int(row['id'])) for person, row in rows.items())):
                raise ValueError('FM changed the results during loading. Load the staff list again.')
            club_ptr = int.from_bytes(read(team + fm26.OFF_T_CLUB, 8), 'little')
            own_club = fm26.read_name(read, club_ptr + fm26.OFF_CL_NAME) if club_ptr else ''
        self.data = {'rows': list(rows.values()), 'default_club': own_club or '',
                     'source': {'name': 'FM Staff Recruitment', 'date': today.isoformat(), 'live': True,
                                'currency': '£', 'note': 'Imported from the filtered Staff Recruitment results in your FM save.'}}
        self.token, self.snapshot = uuid.uuid4().hex, rose.loaded_at
        return {'pool': self.token, 'count': len(rows), 'total': len(entries)}

    def resolve(self, token, snapshot):
        if not self.token or token != self.token or self.snapshot != snapshot:
            raise ValueError('The staff list has changed. Load it again with Ctrl+L.')
        return self.data
