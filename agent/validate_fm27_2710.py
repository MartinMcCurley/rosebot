"""Read-only 27.1.0 validation/export. Does not enable a production build profile.

Run on the desktop with FM paused: python agent/validate_fm27_2710.py --date YYYY-MM-DD
The date must be the date displayed in FM. A unique writable, non-executable
date candidate is required. Single-date evidence is provisional; compare the
resulting player fields with FM and verify the clock on a second date before
adding a production profile. No memory is written and no game time is advanced.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import pickle
import subprocess
import sys
from dataclasses import replace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'RoseAI/ui'))
import career
import engine
import builds
import manager

FINGERPRINT = (0x6af5c68f, 0x18878000)
TABLES = {
    '.?AVACTUAL_PLAYER@db@@': (0x4e893d8, 0),
    '.?AVHUMAN_NON_PLAYER@db@@': (0x4e21778, 1088),
    '.?AVTACTICS_CREATOR_ARRAY@simatch@@': (0x4f199c8, 0),
}


def candidate_from_probe(report, expected_date):
    if tuple(int(v, 16) for v in report['fingerprint']) != FINGERPRINT:
        raise ValueError('Diagnostic is for a different Football Manager build.')
    if '27.1.0+2505117' not in report['versions']:
        raise ValueError('Unexpected game version.')
    for name, (rva, offset) in TABLES.items():
        if not any(int(t['rva'], 16) == rva and t['offset'] == offset
                   for t in report['classes'].get(name, [])):
            raise ValueError('Unexpected RTTI layout: ' + name)
    if report.get('expected_date') != str(expected_date):
        raise ValueError('Diagnostic date does not match the displayed date.')
    clocks = {int(c['rva'], 16) for c in report.get('clock_candidates', [])
              if c.get('writable') is True and c.get('executable') is False}
    if len(clocks) != 1:
        raise ValueError(f'Expected one writable calendar candidate; found {len(clocks)}. '
                         'Keep the diagnostic for manual review.')
    return replace(builds.FM27_2503222, name='FM27 27.1.0+2505117 (validation only)',
                   player_vtable=0x4e893d8, manager_vtable=0x4e21778,
                   tactics_vtable=0x4f199c8, clock_rva=clocks.pop())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', required=True, type=dt.date.fromisoformat)
    args = parser.parse_args()
    output = ROOT / '.rosebot'
    output.mkdir(exist_ok=True)
    probe_path = output / f'build-probe-2710-{args.date}.json'
    subprocess.run([sys.executable, str(ROOT / 'agent/probe_build.py'),
                    '--date', str(args.date), '--output', str(probe_path)], check=True)
    report = json.loads(probe_path.read_text(encoding='utf-8'))
    candidate = candidate_from_probe(report, args.date)

    def checked_candidate(read, base):
        if builds.fingerprint(read, base) != FINGERPRINT:
            raise builds.UnsupportedBuild('Game build changed during validation.')
        for name, (rva, offset) in TABLES.items():
            if not builds.rtti_matches(read, base, FINGERPRINT[1], rva,
                                       name.encode(), offset):
                raise builds.UnsupportedBuild('Live RTTI check failed: ' + name)
        if builds.read_game_date(read, base, candidate) != args.date:
            raise builds.UnsupportedBuild('Live calendar differs from the displayed date.')
        return candidate

    print('Scanning players read-only; keep the save paused...', flush=True)
    rose = engine.Rose()
    with patch.object(builds, 'detect_build', checked_candidate):
        if not rose.attach():
            raise RuntimeError(rose.error)
    humans = manager.managers(rose)
    me = career.manager_for(humans)
    team = career.team_for(rose, humans)
    club = rose.u64(team + engine.fm26.OFF_T_CLUB)
    clubteams = {p.team_addr for p in rose.players if p.team_addr and
                 rose.u64(p.team_addr + engine.fm26.OFF_T_CLUB) == club}
    squad = [p for p in rose.players if p.team_addr in clubteams]
    if not squad or not all(p.gender == 'men' for p in rose.players):
        raise RuntimeError('Club or population validation failed.')
    if builds.read_game_date(rose.read_at, rose.module_base, candidate) != args.date:
        raise RuntimeError('Game date changed during the scan; no snapshot saved.')
    snapshot = {'players': rose.players, 'date': rose.today(), 'manager': me,
                'clubteams': clubteams, 'build': candidate.name,
                'finance': rose.finance(team)}
    report = {'build': candidate.name, 'fingerprint': [hex(v) for v in FINGERPRINT],
              'date': str(rose.today()), 'clock_rva': hex(candidate.clock_rva),
              'clock_validation': 'single date; requires independent second-date check',
              'manager': me, 'players': len(rose.players), 'population': rose.population,
              'club_players': len(squad), 'finance': snapshot['finance'],
              'invalid_abilities': sum(not (0 <= p.ca <= 200 and 0 <= p.pa <= 200)
                                       for p in rose.players),
              'named': sum(bool(p.name) for p in rose.players),
              'squad': [{'name': p.name, 'uid': p.uid, 'dob': str(p.dob),
                         'ca': p.ca, 'pa': p.pa, 'positions': p.positions,
                         'attributes': p.attributes, 'wage': p.wage,
                         'expiry': str(p.contract_expiry), 'value': p.value,
                         'height': p.height_cm} for p in squad]}
    snapshot_path = output / f'live_snapshot_2710_{args.date}.pkl'
    report_path = output / f'patch-validation-2710-{args.date}.json'
    snapshot_path.write_bytes(pickle.dumps(snapshot))
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'squad'}, indent=2))
    print('Saved ' + str(report_path), flush=True)


if __name__ == '__main__':
    main()
