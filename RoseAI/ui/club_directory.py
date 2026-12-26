"""Named clubs and their observed playing squads from the verified forward rosters."""
from collections import Counter, defaultdict
from statistics import mean, median
import struct

import development
import engine

fm26 = engine.fm26
builds = engine.builds


def observed_finances(finance):
    if not finance:
        return {}
    fields = ('bank_balance', 'transfer_budget', 'wage_ceiling', 'wage_committed', 'corporate_facilities')
    observed = {key:finance[key] for key in fields if finance.get(key) is not None}
    if 'wage_ceiling' in observed and 'wage_committed' in observed:
        # Older managed-club snapshots clamped negative headroom. Recover the
        # signed figure from the two dated amounts in that same snapshot.
        observed['wage_headroom'] = observed['wage_ceiling'] - observed['wage_committed']
    return observed


def summary(uid, name, players, today, senior=None):
    ages = [age for p in players if (age := development.age_on(p.dob, today)) is not None and 0 <= age <= 120]
    wages = [p.wage for p in players if p.wage is not None and p.wage >= 0]
    ability = [p.ca for p in senior or () if 1 <= p.ca <= 200]
    return {'uid': uid, 'name': name or f'Club {uid}', 'roster_size': len(players),
            'median_age': median(ages) if ages else None, 'age_known': len(ages),
            'first_team_ca': round(mean(ability), 1) if ability else None,
            'first_team_size': len(senior) if senior is not None else None,
            'ca_known': len(ability), 'wage_known': len(wages),
            'weekly_wages': sum(wages) if wages else None}


def build(rose, read):
    membership = rose.rosters
    if not membership or not rose.build.roster_offsets:
        raise ValueError('This read has no verified club rosters.')
    by_address = {p.address: p for p in rose.players}
    # Players may occur on a parent and a borrowing club's list. Use the
    # actual playing team's list to resolve double membership where possible.
    claims = defaultdict(set)
    active_team = {}
    for club, teams in membership.club_teams.items():
        for team in teams:
            for address in membership.team_players[team]:
                player = by_address.get(address)
                if player is not None:
                    claims[address].add(club)
                    if player.team_addr == team:
                        active_team[address] = club
    squads = defaultdict(set)
    for address, clubs in claims.items():
        owner = active_team.get(address)
        if owner is None and len(clubs) == 1:
            owner = next(iter(clubs))
        if owner is not None:
            squads[owner].add(address)
    identities = {}
    for club in squads:
        identity = read(club + 12, 4)
        uid = int.from_bytes(identity, 'little') if len(identity) == 4 else 0
        if 0 < uid < 0xffffffff:
            identities[club] = uid
    counts = Counter(identities.values())
    rows, members = [], {}
    today = rose.today()
    for club, uid in identities.items():
        if counts[uid] != 1:
            continue
        addresses = squads[club]
        players = [by_address[address] for address in addresses]
        # FM27 stores its senior team first in the club vector. Recheck the
        # original vector and its entries against this read's roster lists.
        header = read(club + rose.build.roster_offsets[0], 16)
        first_team = None
        if len(header) == 16:
            start, end = struct.unpack('<QQ', header)
            if start and end - start == 8 * len(membership.club_teams[club]):
                first = read(start, 8)
                candidate = int.from_bytes(first, 'little')
                if len(first) == 8 and candidate in membership.club_teams[club]:
                    first_team = candidate
        senior = ([by_address[addr] for addr in addresses & membership.team_players[first_team]]
                  if first_team is not None else None)
        name = fm26.read_club_display_name(read, club)
        if not name:
            # A loaned-in player can carry the abbreviation of a different
            # team. Use only names whose playing team belongs to this club.
            labels = Counter(p.club for p in players if p.club and p.team_addr in membership.club_teams[club])
            name = labels.most_common(1)[0][0] if labels else None
        row = summary(uid, name, players, today, senior)
        finance = engine.club_finances.read_finances(read, club, rose.build, getattr(rose, 'module_base', None))
        row.update(observed_finances(finance))
        rows.append(row)
        members[str(uid)] = sorted(addresses)
    if not rows:
        raise ValueError('No uniquely identified club rosters are available in this read.')
    return {'rows': rows, 'members': members, 'date': str(rose.today()), 'stamp': str(rose.loaded_at)}


def live(rose):
    cached = getattr(rose, '_club_directory', None)
    if cached and cached['stamp'] == str(rose.loaded_at):
        return cached
    if not rose.players or not rose.rosters or not rose.pid:
        raise ValueError('Read this career to build the clubs directory.')
    handle = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, rose.pid)
    if not handle:
        raise ValueError('Football Manager is unavailable. Open the saved directory after disconnecting.')
    try:
        def read(address, size):
            return rose._read(handle, address, size)

        def current_day():
            return builds.read_game_date(read, rose.module_base, rose.build) == rose.game_date
        if not current_day():
            raise ValueError('The game date changed. Update Rosebot to load the clubs directory.')
        directory = build(rose, read)
        if not current_day():
            raise ValueError('The game date changed while reading clubs. Update Rosebot.')
        rose._club_directory = directory
        return directory
    finally:
        engine.k32.CloseHandle(handle)


def saved(population, uid, name):
    directory = population.directory()
    managed_funds = observed_finances(getattr(population, 'managed_budget', None))
    if directory:
        rows = [{**managed_funds, **row} if row['uid'] == uid else row for row in directory['rows']]
        return {'rows': rows, 'date': directory['date'], 'source': 'Saved club rosters'}
    addresses = population.member_addresses(uid)
    if not addresses:
        return {'rows': [], 'message': 'This saved read has no verified club rosters.'}
    players = [p for p in population.players if p.address in addresses]
    row = summary(uid, name, players, population.today())
    row.update(managed_funds)
    return {'rows': [row], 'date': str(population.today()), 'source': 'Saved managed-club roster only'}
