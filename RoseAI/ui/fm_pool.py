"""Read the result vector of the manager's FM27 Player Database search."""
import hashlib
import struct
from contextlib import contextmanager

from rosters import _vector


class PlayerPool:
    def __init__(self):
        self.token = self.snapshot = None
        self.members = frozenset()

    def load(self, rose, team):
        with search_session(rose, team, 'Player Database') as (read, session, vtable):
            members, total = read_results(read, session, vtable, team, rose.players)
        digest = hashlib.sha256(str(rose.loaded_at).encode())
        for a in sorted(members):
            digest.update(struct.pack('<Q', a))
        self.token = digest.hexdigest()
        self.members, self.snapshot = members, rose.loaded_at
        return {'pool': self.token, 'count': len(members), 'total': total}

    def resolve(self, token, snapshot):
        if token != self.token or self.snapshot != snapshot:
            raise ValueError('The FM list has changed. Load it again with Ctrl+L.')
        return self.members


@contextmanager
def search_session(rose, team, screen):
    if not rose.build or not rose.build.search_session_vtable:
        raise ValueError('Live list loading requires a supported FM27 build.')
    import engine
    vtable = struct.pack('<Q', rose.module_base + rose.build.search_session_vtable)
    candidates = rose.scan(vtable)
    h = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, rose.pid)
    if not h:
        raise ValueError('Football Manager closed. Read the game again.')
    try:
        def read(address, size):
            return rose._read(h, address, size)
        session = select_session(read, candidates, vtable, team, screen=screen)
        header = read(session, 0x60)
        yield read, session, vtable
        if (read(session, 0x60) != header or
                select_session(read, candidates, vtable, team, screen=screen) != session):
            raise ValueError('FM changed the search during loading. Load the list again.')
    finally:
        engine.k32.CloseHandle(h)


def select_session(read, candidates, vtable, team, *, screen=None):
    bound = []
    initialized = []
    for address in candidates:
        header = read(address, 0x60)
        if (len(header) != 0x60 or header[:8] != vtable
                or int.from_bytes(header[0x48:0x50], 'little') != team):
            continue
        if screen:
            # FM reuses the same object for the two recruitment screens, even
            # when all results are player-coaches or both searches are empty.
            kind = 2 if screen == 'Staff Recruitment' else 1
            if header[0x5c] != kind or not header[0x5e]:
                continue
            # A completed Player Database list can have different +50/+58
            # counters (2,660 displayed rows on 27.1.1). Check the player
            # result vector and row identities across the read instead.
            if kind == 2 and header[0x50:0x54] != header[0x58:0x5c]:
                continue
        bound.append(address)
        # A spare session can already belong to our team while both vectors
        # and the completed search counter are still zero. Keep completed
        # zero-result searches eligible even when their buffers are empty.
        if any(header[0x10:0x40]) or any(header[0x58:0x5c]):
            initialized.append(address)
    if len(bound) == 1:
        return bound[0]
    if len(initialized) == 1:
        return initialized[0]
    if len(initialized) > 1:
        raise ValueError(f'FM has multiple recruitment searches with results. Refresh {screen or "Player Database"} and load it again.')
    raise ValueError(f'Open Recruitment > {screen or "Player Database"} in FM and reapply your search filters.')


def read_results(read, session, vtable, team, players):
    def bound():
        return read(session, 8) == vtable and read(session + 0x48, 8) == struct.pack('<Q', team)
    if not bound():
        raise ValueError('The FM search changed. Load the list again.')
    by_person = {p.address + 648 + p.person_shift: p for p in players}
    rows = _vector(read, session + 0x10, 1_000_000)
    members = set()
    identities = {}
    for row in rows:
        ptr = read(row, 8)
        if len(ptr) != 8 or not int.from_bytes(ptr, 'little'):
            raise ValueError('FM is updating its player list. Load it again.')
        person = int.from_bytes(ptr, 'little')
        identities[row] = ptr
        player = by_person.get(person)
        if player:
            if read(person + 12, 4) != struct.pack('<I', player.uid):
                raise ValueError('The save has changed. Read the game again before loading the list.')
            members.add(player.address)
    if (not bound() or _vector(read, session + 0x10, 1_000_000) != rows or
            any(read(row, 8) != ptr for row, ptr in identities.items())):
        raise ValueError('FM changed the results during loading. Load the list again.')
    return frozenset(members), len(rows)
