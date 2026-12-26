"""Club identity for the career selected by the desktop launcher."""
import os
from pathlib import Path

PROFILE = os.environ.get('ROSE_CAREER', 'rangers')
if PROFILE not in ('rangers', 'billericay'):
    raise ValueError('Unknown Rosebot career: ' + PROFILE)
BILLERICAY = PROFILE == 'billericay'
NAME = 'No Marty No Party'
CLUB = 'Billericay Town' if BILLERICAY else 'Rangers'
CLUB_UID = 4002011 if BILLERICAY else 1570
DEFAULT_TACTIC = 'config:fm27_billericay_2413' if BILLERICAY else 'config:fm27_rangers_22213'
SCOPE = f'FM27:{CLUB_UID}:{NAME}'
DATA = Path(__file__).resolve().parents[2] / '.rosebot'
if BILLERICAY:
    DATA = DATA / PROFILE


def manager_for(managers):
    return next((m for m in managers if m.get('team') and
                 m.get('name', '').strip().casefold() in
                 ('no marty no party', 'no marty no party mccurley')), None)


def team_for(rose, managers, requested=None):
    me = manager_for(managers)
    if not rose.build or not rose.build.name.startswith('FM27') or not me:
        raise ValueError(f'Load {NAME} at {CLUB} in FM27 to use this workspace.')
    team = int(me['team'], 16)
    club = rose.u64(team + 48)
    uid = int.from_bytes(rose.read_at(club + 12, 4), 'little') if club else None
    if uid != CLUB_UID or (requested is not None and requested != team):
        raise ValueError(f'This workspace is locked to {NAME} at {CLUB}.')
    return team
