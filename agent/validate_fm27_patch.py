"""Read-only validation of the November FM27 patch before enabling its profile."""
import collections
import json
import pickle
from pathlib import Path
import struct
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'RoseAI/ui'))
import engine
import manager
import server
import builds

CANDIDATE = builds.FM27_2701

def checked_candidate(read, base):
    assert builds.fingerprint(read, base) == (0x6ae8b5a4, 0x17cb9000)
    for rva, name, offset in (
        (CANDIDATE.player_vtable, b'.?AVACTUAL_PLAYER@db@@', 0),
        (CANDIDATE.manager_vtable, b'.?AVHUMAN_NON_PLAYER@db@@', 1088),
        (CANDIDATE.tactics_vtable, b'.?AVTACTICS_CREATOR_ARRAY@simatch@@', 0),
    ):
        assert builds.rtti_matches(read, base, 0x17cb9000, rva, name, offset)
    return CANDIDATE

def main():
    rose = engine.Rose()
    with patch.object(builds, 'detect_build', checked_candidate):
        assert rose.attach(), rose.error
    me = server.find_user_manager(manager.managers(rose))
    assert me and me['team'], 'Could not identify the human manager'
    team = int(me['team'], 16)
    club = rose.u64(team + engine.fm26.OFF_T_CLUB)
    clubteams = {p.team_addr for p in rose.players if p.team_addr and
                 p.club == me['club'] and rose.u64(p.team_addr + engine.fm26.OFF_T_CLUB) == club}
    squad = [p for p in rose.players if p.team_addr in clubteams]
    snapshot = {'players': rose.players, 'date': rose.today(), 'manager': me,
                'clubteams': clubteams, 'build': CANDIDATE.name,
                'finance': rose.finance(team)}
    (ROOT / '.rosebot/live_snapshot_2026-11-11.pkl').write_bytes(pickle.dumps(snapshot))
    # Inspect PE section ownership of both date candidates. A date-shaped
    # instruction in executable .text must never become a calendar field.
    header = rose.read_at(rose.module_base, 16384)
    pe = struct.unpack_from('<I', header, 60)[0]
    count = struct.unpack_from('<H', header, pe + 6)[0]
    optlen = struct.unpack_from('<H', header, pe + 20)[0]
    sections = []
    for i in range(count):
        off = pe + 24 + optlen + i * 40
        name = header[off:off + 8].rstrip(b'\0').decode()
        size, rva = struct.unpack_from('<II', header, off + 8)
        flags = struct.unpack_from('<I', header, off + 36)[0]
        for clock in (0xd56590, CANDIDATE.clock_rva):
            if rva <= clock < rva + size:
                sections.append({'candidate': hex(clock), 'section': name,
                                 'flags': hex(flags), 'bytes': rose.read_at(rose.module_base + clock - 16, 48).hex()})
    report = {'build': CANDIDATE.name, 'date': str(rose.today()), 'manager': me,
              'players': len(rose.players), 'club_players': len(squad),
              'finance': snapshot['finance'], 'clock_sections': sections,
              'invalid_abilities': sum(not (0 <= p.ca <= 200 and 0 <= p.pa <= 200) for p in rose.players),
              'named': sum(bool(p.name) for p in rose.players),
              'squad': [{'name': p.name, 'uid': p.uid, 'addr': hex(p.address),
                         'dob': str(p.dob), 'ca': p.ca, 'pa': p.pa,
                         'positions': p.positions, 'attributes': p.attributes,
                         'wage': p.wage, 'expiry': str(p.contract_expiry),
                         'value': p.value, 'height': p.height_cm} for p in squad]}
    (ROOT / '.rosebot/patch-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'squad'}, indent=2))
    print(json.dumps([{'name': p.name, 'ca': p.ca, 'pa': p.pa} for p in squad], ensure_ascii=True))

if __name__ == '__main__':
    main()
