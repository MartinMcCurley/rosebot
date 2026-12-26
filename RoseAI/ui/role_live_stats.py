"""Read the attached player's league, cup and continental season totals.

The FM27 season link and native record fields were documented by FMMT 27
(github.com/fmoreoo/FMMT-27/blob/main/reader/fm27.py). The March 2027
Rangers save was used to check FM 27.1.1 against its separate competition
summaries and fmsave's independently decoded records.
"""
import struct

import builds
import fm26
from selection import player_key


SCOPE = 'Player season totals across league, domestic cup and continental matches'
SCOPE_POINTERS = 0x28  # league, cup, continental, international, competitive total
U64 = struct.Struct('<Q')
U16 = struct.Struct('<H')
DETAIL = {
    'passes': 0x08, 'passes_completed': 0x0a, 'tackles_attempted': 0x0c,
    'tackles_won': 0x0e, 'headers_attempted': 0x10, 'headers_won': 0x12,
    'dribbles': 0x14, 'shots': 0x1a, 'shots_on_target': 0x1c,
    'distance_tenths_km': 0x2e, 'saves_tipped': 0x32, 'key_passes': 0x36,
    'interceptions': 0x3c, 'shots_faced': 0x40, 'possession_won': 0x46,
    'xg': 0x48, 'xa': 0x4a, 'clearances': 0x4c, 'progressive_passes': 0x64,
    'pressures_attempted': 0x66, 'open_play_key_passes': 0x6a,
    'crosses': 0x70, 'crosses_completed': 0x72,
}


def _sample(read, link, keeper):
    if not link:
        return None
    block = read(link + SCOPE_POINTERS, 40)
    if len(block) != 40:
        return None
    pointers = struct.unpack('<5Q', block)
    if not pointers[4]:
        return None
    parts = []
    for ptr in (*pointers[:3], pointers[4]):
        if not ptr:
            parts.append(None)
            continue
        header = read(ptr, 32)
        if len(header) != 32:
            return None
        detail = U64.unpack_from(header)[0]
        data = read(detail, 120) if detail else b''
        if detail and len(data) != 120:
            return None
        minutes = U16.unpack_from(header, 10)[0]
        if minutes > 150 * (header[12] + header[13]):
            return None
        parts.append((minutes, header[15], header[16], header[17], data))
    total = parts[-1]
    played = [part for part in parts[:3] if part and part[0] > 0]
    if not total[0] or any(sum(p[i] for p in parts[:3] if p) != total[i] for i in range(4)):
        return None
    # The game stores the combined header separately. Check its stability as
    # well as each competition's independent contribution before using it.
    if read(link + SCOPE_POINTERS, 40) != block or read(pointers[4], 32) != header:
        return None
    minutes, goals, assists, conceded, raw = total
    scale = 90 / minutes
    metrics = {'goals_p90': goals * scale, 'assists_p90': assists * scale}
    if keeper:
        metrics['goals_conceded_p90'] = conceded * scale
    result = {'minutes': minutes, 'metrics': metrics}
    if not raw or any(not p[4] for p in played):
        return result
    values = {}
    for field, offset in DETAIL.items():
        combined = U16.unpack_from(raw, offset)[0]
        if combined != sum(U16.unpack_from(p[4], offset)[0] for p in played):
            continue
        values[field] = combined

    def rate(field, divisor=1):
        if field in values:
            metrics[field + '_p90'] = values[field] * scale / divisor

    def pct(key, numerator, denominator):
        if denominator and numerator is not None and 0 <= numerator <= denominator:
            metrics[key] = 100 * numerator / denominator

    # Reduced-detail competitions retain basic match events. If even the
    # played competitions have no detailed events, only use the header.
    if any(not any(p[4][8:]) for p in played):
        return result
    pct('pass_accuracy_pct', values.get('passes_completed'), values.get('passes'))
    if keeper:
        for part in played:
            faced = U16.unpack_from(part[4], DETAIL['shots_faced'])[0]
            distance = U16.unpack_from(part[4], DETAIL['distance_tenths_km'])[0]
            if not faced and (part[3] or not distance):
                return result
        rate('progressive_passes')
        # For keepers these two aerial fields are saves held and parried.
        fields = ('headers_attempted', 'headers_won', 'saves_tipped')
        if all(field in values for field in fields) and 'shots_faced' in values:
            saves = sum(values[field] for field in fields)
            faced = values['shots_faced']
            if saves <= faced and (faced or not conceded):
                metrics['saves_p90'] = saves * scale
                pct('save_pct', saves, faced)
        return result
    rate('shots')
    rate('xg', 100)
    rate('xa', 100)
    pct('shots_on_target_pct', values.get('shots_on_target'), values.get('shots'))
    if values.get('tackles_won', 0) <= values.get('tackles_attempted', 0):
        rate('tackles_won')
    # Some leagues simulate only basic events. FMMT's completeness check
    # uses 8.5 km/90. Apply it to each played competition to avoid treating
    # a partial season's crossing or aerial counts as complete.
    if any(18 * U16.unpack_from(p[4], DETAIL['distance_tenths_km'])[0] < 17 * p[0] for p in played):
        return result
    for field in ('key_passes', 'open_play_key_passes', 'progressive_passes', 'dribbles',
                  'interceptions', 'clearances', 'possession_won', 'pressures_attempted'):
        rate(field)
    if values.get('crosses_completed', 0) <= values.get('crosses', 0):
        rate('crosses')
        rate('crosses_completed')
        pct('cross_accuracy_pct', values.get('crosses_completed'), values.get('crosses'))
    if values.get('headers_won', 0) <= values.get('headers_attempted', 0):
        rate('headers_won')
        pct('headers_won_pct', values.get('headers_won'), values.get('headers_attempted'))
    return result


def report(rose, roster):
    """Called under the snapshot lock with manager.club_roster's player objects."""
    build = getattr(rose, 'build', None)
    unavailable = {'available': False, 'players': {}, 'scope': SCOPE, 'game_date': None,
                   'source': None, 'message': 'Live match statistics require a current read of a supported FM27 build.'}
    if getattr(build, 'season_stats_offset', None) is None or not getattr(rose, 'pid', None):
        return unavailable
    import engine
    handle = engine.k32.OpenProcess(engine.PROCESS_ACCESS, False, rose.pid)
    if not handle:
        return unavailable
    try:
        def read(address, size):
            return rose._read(handle, address, size)

        def current():
            return builds.read_game_date(read, rose.module_base, build) == rose.game_date

        if not current():
            return unavailable
        players = {}
        identified = 0
        for p in roster:
            vtable_rva = build.player_staff_vtable if p.person_shift else build.player_vtable
            if read(p.address, 8) != U64.pack(rose.module_base + vtable_rva):
                continue
            uid = read(p.address + fm26.OFF_UID + p.person_shift, 4)
            dob = read(p.address + fm26.OFF_DOB + p.person_shift, 4)
            if (uid != struct.pack('<I', p.uid) or len(dob) != 4 or not p.dob
                    or fm26.decode_dob(int.from_bytes(dob, 'little')) != p.dob):
                continue
            identified += 1
            link = read(p.address + build.season_stats_offset, 8)
            if len(link) != 8:
                continue
            sample = _sample(read, U64.unpack(link)[0], p.positions.get('GK', 0) >= 15)
            if sample and read(p.address + build.season_stats_offset, 8) == link:
                players[player_key(p)] = sample
        if (roster and not identified) or not current():
            return unavailable
        return {'available': True, 'players': players, 'scope': SCOPE, 'source': 'Live Football Manager',
                'game_date': str(rose.game_date), 'build': build.name}
    except builds.UnsupportedBuild:
        return unavailable
    finally:
        engine.k32.CloseHandle(handle)
