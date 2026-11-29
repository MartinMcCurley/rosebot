"""Forward club and team membership lists in the loaded FM database."""
from dataclasses import dataclass
import struct

import builds
import fm26


def _vector(read, address, limit):
    header = read(address, 24)
    if len(header) == 24:
        start, end, capacity = struct.unpack('<3Q', header)
        if start == end == capacity == 0:
            return frozenset()
        if (0x10000 <= start <= end <= capacity < 2**47
                and (start | end | capacity) % 8 == 0 and end-start <= limit*8):
            data = read(start, end-start) if end > start else b''
            if len(data) == end-start and read(address, 24) == header:
                members = frozenset(value for value, in struct.iter_unpack('<Q', data))
                if all(0x10000 <= value < 2**47 and value % 8 == 0 for value in members):
                    return members
    raise builds.UnsupportedBuild('Could not verify the game roster lists. Update again after FM finishes loading.')


@dataclass
class Membership:
    club_teams: dict
    team_players: dict

    @classmethod
    def read(cls, read, players, offsets):
        clubs_offset, players_offset = offsets
        teams = {p.team_addr for p in players if p.team_addr}
        def parent(team):
            data = read(team + fm26.OFF_T_CLUB, 8)
            if len(data) != 8:
                raise builds.UnsupportedBuild('Could not verify a team’s club. Read the game again.')
            return int.from_bytes(data, 'little')
        clubs = {parent(t) for t in teams} - {0}
        club_teams = {c: _vector(read, c + clubs_offset, 256) for c in clubs}
        for club, listed in club_teams.items():
            if any(parent(t) != club for t in listed):
                raise builds.UnsupportedBuild('The club and team roster lists changed. Read the game again.')
            teams.update(listed)
        return cls(club_teams, {t: _vector(read, t + players_offset, 4096) for t in teams})

    def club_members(self, club):
        if club not in self.club_teams:
            raise builds.UnsupportedBuild('This club’s roster is unavailable. Read the game again.')
        return set().union(*(self.team_players[t] for t in self.club_teams[club]))

    def retained(self, players):
        # A record may appear on multiple rosters, including a different team
        # from its back-pointer. Free agents and contractual records stay visible.
        listed = set().union(*self.team_players.values())
        return [p for p in players if not p.team_addr or p.contract_addr or p.address in listed]

    def loan_directions(self, club, squad):
        """Classify loans from the club roster, employment team and current playing team."""
        own_teams = self.club_teams[club]
        foreign_teams = {t for owner, teams in self.club_teams.items() if owner != club for t in teams}
        directions = {}
        for p in squad:
            if p.contract_team_addr in foreign_teams:
                directions[p.address] = 'in'
            elif (p.contract_team_addr in own_teams and p.team_addr in foreign_teams
                  and p.address in self.team_players.get(p.team_addr, ())):
                directions[p.address] = 'out'
        return directions
