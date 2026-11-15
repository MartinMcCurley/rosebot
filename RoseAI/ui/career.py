"""Martin's single supported workspace. Search can still scout other clubs."""
NAME = 'No Marty No Party'
SCOPE = 'FM27:1570:No Marty No Party'
CLUB_UID = 1570


def manager_for(managers):
    return next((m for m in managers if m.get('team') and
                 m.get('name', '').strip().casefold() in
                 ('no marty no party', 'no marty no party mccurley')), None)


def team_for(rose, managers, requested=None):
    me = manager_for(managers)
    if not rose.build or not rose.build.name.startswith('FM27') or not me:
        raise ValueError('Load No Marty No Party at Rangers in FM27 to use Martin’s workspace.')
    team = int(me['team'], 16)
    club = rose.u64(team + 48)
    uid = int.from_bytes(rose.read_at(club + 12, 4), 'little') if club else None
    if uid != CLUB_UID or (requested is not None and requested != team):
        raise ValueError('This workspace is locked to No Marty No Party at Rangers.')
    return team
