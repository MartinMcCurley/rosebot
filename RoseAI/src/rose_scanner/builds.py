"""Build-specific addresses, checked before interpreting any live records.

The shared player layout remains in fm26.py. FM27 evidence and limitations:
docs/fm27_upgrade.md. All addresses here are relative to game_plugin.dll.
"""
from dataclasses import dataclass, replace
import struct
import datetime as dt


FM_NAMES = {"fm.exe", "fm26.exe", "fm2026.exe", "footballmanager2026.exe",
            "fm27.exe", "fm2027.exe", "footballmanager2027.exe"}


class UnsupportedBuild(ValueError):
    pass


@dataclass(frozen=True)
class Build:
    name: str
    player_vtable: int
    manager_vtable: int
    tactics_vtable: int
    finance_offsets: tuple
    experimental: bool = False
    clock_rva: int | None = None
    player_gender_offset: int | None = None
    club_gender_offset: int = 0x161
    roster_offsets: tuple[int, int] | None = None  # club teams, team players
    search_session_vtable: int | None = None
    player_staff_vtable: int | None = None
    staff_person_vtables: tuple[int, ...] = ()
    full_finance_vtable: int | None = None
    corporate_facilities_offset: int | None = None
    player_person_vtable: int | None = None
    player_search_uid_offset: int | None = None
    staff_search_key_offset: int | None = None  # database index followed by UID
    club_coaching_offset: int | None = None
    club_directory_offsets: tuple[int, int, int, int] | None = None  # medical, recruitment, board, director
    season_stats_offset: int | None = None  # shared by players and player/coaches

    def player_person_signature(self, base):
        if self.player_person_vtable is not None:
            return (base + self.player_person_vtable).to_bytes(8, "little")

    def rtti_checks(self):
        """Expected class and subobject displacement for each registered table."""
        yield self.player_vtable, b".?AVACTUAL_PLAYER@db@@", 0
        yield self.manager_vtable, b".?AVHUMAN_NON_PLAYER@db@@", 1088
        yield self.tactics_vtable, b".?AVTACTICS_CREATOR_ARRAY@simatch@@", 0
        if self.player_person_vtable is not None:
            yield self.player_person_vtable, b".?AVACTUAL_PLAYER@db@@", 648
        if self.player_staff_vtable is not None:
            yield self.player_staff_vtable, b".?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@", 0
        if self.staff_person_vtables:
            staff, player_staff = self.staff_person_vtables
            yield staff, b".?AVACTUAL_NON_PLAYER@db@@", 256
            yield player_staff, b".?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@", 896
        if self.search_session_vtable is not None:
            yield self.search_session_vtable, b".?AVPERSON_SEARCH_EDIT_SESSION@@", 0
        if self.full_finance_vtable is not None:
            yield self.full_finance_vtable, b".?AVCLUB_FINANCE@db@@", 0


FM26 = Build("FM26 legacy layout", 0x4509828, 0x44a5238, 0x4590e48,
             (1996, 2000, 2064, 2076))
FM27 = Build("FM27 27.0.0+2486695", 0x4d27228, 0x4cc08d8, 0x4db8cc8,
             (1988, 1992, 2056, 2068), True, 0x56ad378,
             club_gender_offset=0xb9)
FM27_FINGERPRINT = (0x6adfb11c, 0x19e69000)
# RTTI rediscovered and player/finance fields checked against the live UI on
# 11 November 2026. The clock is in writable, non-executable .xpdata; its
# 2026-09-07 value agrees with the displayed save date. See fm27_upgrade.md.
FM27_2701 = Build("FM27 27.0.1+2494687", 0x4e2b4e8, 0x4dc4938, 0x4ebd5f8,
                  (1988, 1992, 2056, 2068), True, 0x57ca3b8,
                  player_gender_offset=0x2a1, club_gender_offset=0xb9)
FM27_2701_FINGERPRINT = (0x6ae8b5a4, 0x17cb9000)
# 12 November repack: rediscovered RTTI and the native clock retain their RVAs.
# Player fields and finances checked against the live save; see fm27_upgrade.md.
FM27_2503222 = replace(FM27_2701, name="FM27 27.0.1+2503222")
FM27_2503222_FINGERPRINT = (0x6af38e5c, 0x185fa000)
# 22 November: RTTI verified in the installed PE and desktop live probe.
# The writable/non-executable clock matches the displayed 10 October date.
# All 107 tracked players' abilities, attributes and positions match the prior
# same-date capture. Live day transition remains unverified; keep experimental.
FM27_2710 = replace(FM27_2503222, name="FM27 27.1.0+2505117",
                    player_vtable=0x4e893d8, manager_vtable=0x4e21778,
                    tactics_vtable=0x4f199c8, clock_rva=0x58268e0)
FM27_2710_FINGERPRINT = (0x6af5c68f, 0x18878000)
FM27_2711 = replace(FM27_2710, name="FM27 27.1.1+2511875", roster_offsets=(24, 56),
                    player_person_vtable=0x4e89908, season_stats_offset=264,
                    search_session_vtable=0x5037708, player_staff_vtable=0x50eaaf8,
                    staff_person_vtables=(0x4eecf78, 0x50eb028),
                    full_finance_vtable=0x4e52c38, corporate_facilities_offset=0x8ad)
FM27_2711_FINGERPRINT = (0x6aff57a2, 0x1849a000)
# Steam, 9 December 2026. See fm27_upgrade.md for the live layout checks.
FM27_2720 = replace(FM27_2711, name="FM27 27.2.0+2531741",
                    player_vtable=0x4ee5638, manager_vtable=0x4e7bfe8,
                    tactics_vtable=0x4f744e8, clock_rva=0x5883560,
                    player_person_vtable=0x4ee5b68,
                    search_session_vtable=0x5092f78, player_staff_vtable=0x5141848,
                    staff_person_vtables=(0x4f48ea8, 0x5141d78),
                    full_finance_vtable=0x4eaeaf8,
                    player_search_uid_offset=0x24, staff_search_key_offset=0x20,
                    club_coaching_offset=120, club_directory_offsets=(96, 144, 272, 328))
FM27_2720_FINGERPRINT = (0x6b132166, 0x17fcc000)
# Steam, 15 December 2026. The object layouts are shared with 27.2.0.
FM27_2721 = replace(FM27_2720, name="FM27 27.2.1+2536568",
                    player_vtable=0x4ee6638, manager_vtable=0x4e7cfe8,
                    tactics_vtable=0x4f754e8, clock_rva=0x5884560,
                    player_person_vtable=0x4ee6b68,
                    search_session_vtable=0x5093f78, player_staff_vtable=0x5142848,
                    staff_person_vtables=(0x4f49ea8, 0x5142d78),
                    full_finance_vtable=0x4eafaf8)
FM27_2721_FINGERPRINT = (0x6b1bd38e, 0x188ff000)
FINGERPRINT_PROFILES = {FM27_FINGERPRINT: FM27,
                        FM27_2701_FINGERPRINT: FM27_2701,
                        FM27_2503222_FINGERPRINT: FM27_2503222,
                        FM27_2710_FINGERPRINT: FM27_2710,
                        FM27_2711_FINGERPRINT: FM27_2711,
                        FM27_2720_FINGERPRINT: FM27_2720,
                        FM27_2721_FINGERPRINT: FM27_2721}


def read_game_date(read, base, build):
    """Native calendar: year in the high word, day in the low nine bits.

    Bits 9..15 contain time-of-day state, so this is NOT decode_dob's format.
    The FM27 global was verified on 1 and 3 July as the live save advanced.
    A known clock becoming unreadable must not silently become an estimate.
    """
    if build.clock_rva is None:
        return None
    data = read(base + build.clock_rva, 4)
    if len(data) == 4:
        raw = int.from_bytes(data, "little")
        year, day = raw >> 16, raw & 0x1ff
        if 1900 <= year <= 2400 and 1 <= day <= 366:
            date = dt.date(year, 1, 1) + dt.timedelta(days=day - 1)
            if date.year == year:
                return date
    raise UnsupportedBuild("The live game clock is unavailable or invalid. Load a save and attach again.")


def fingerprint(read, base):
    header = read(base, 4096)
    if len(header) < 64 or header[:2] != b"MZ":
        raise UnsupportedBuild("Cannot read game_plugin.dll's PE header.")
    pe = struct.unpack_from("<I", header, 60)[0]
    if pe + 84 > len(header) or header[pe:pe + 4] != b"PE\0\0":
        raise UnsupportedBuild("Invalid game_plugin.dll PE header.")
    if struct.unpack_from("<H", header, pe + 24)[0] != 0x20b:
        raise UnsupportedBuild("Rosebot requires a 64-bit Football Manager build.")
    return (struct.unpack_from("<I", header, pe + 8)[0],
            struct.unpack_from("<I", header, pe + 80)[0])


def rtti_matches(read, base, image_size, rva, name, offset):
    """Check the x64 complete-object locator, including subobject displacement."""
    if not 8 <= rva < image_size:
        return False
    data = read(base + rva - 8, 8)
    if len(data) != 8:
        return False
    col = int.from_bytes(data, "little")
    if not base <= col <= base + image_size - 24:
        return False
    data = read(col, 24)
    if len(data) != 24:
        return False
    sig, displacement, _, td, _, self_rva = struct.unpack("<6I", data)
    if (sig != 1 or displacement != offset or self_rva != col - base
            or not 0 < td < image_size - 16 - len(name)):
        return False
    return read(base + td + 16, len(name) + 1) == name + b"\0"


def detect_build(read, base):
    stamp, size = fingerprint(read, base)
    build = FINGERPRINT_PROFILES.get((stamp, size), FM26)
    if not all(rtti_matches(read, base, size, *check) for check in build.rtti_checks()):
        raise UnsupportedBuild(
            "Unsupported Football Manager build (PE %08x, image %08x). "
            "No player data was decoded. Run python agent/probe_build.py "
            "to collect the new build's addresses." % (stamp, size))
    return build


def validate_players(players):
    """Reject a shifted layout even if a class still has the same address."""
    if not players:
        raise UnsupportedBuild("No player records found. Load a save and attach again.")
    valid = sum(0 <= p.ca <= 200 and 0 <= p.pa <= 200 and p.dob is not None
                and all(0 <= v <= 20 for v in p.positions.values())
                and all(0 <= v <= 100 for v in p.raw.values()) for p in players)
    if valid / len(players) < 0.98:
        raise UnsupportedBuild("Player layout validation failed; refusing to show unreliable data.")
