"""Rose-bot engine: attach to FM26, read every player, score them.

Deliberately dependency-free (ctypes + stdlib only) so it runs on whatever
Python is on the machine. See ../src/rose_scanner/fm26.py for the record layout
and how it was derived from RTTI.
"""

from __future__ import annotations

import collections
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import os
import statistics
import sys
import threading
import time
from ctypes import POINTER, Structure, byref, sizeof

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "rose_scanner"))
import fm26  # noqa: E402
import builds  # noqa: E402
import club_finances  # noqa: E402
import rosters  # noqa: E402
import weights  # noqa: E402
import ratings  # noqa: E402
import matchlab  # noqa: E402
import development

VTABLE_RVA = 0x4509828          # game_plugin.dll + this = db::ACTUAL_PLAYER vtable
FM_NAMES = builds.FM_NAMES

# ---------------------------------------------------------------- win32
PROCESS_ACCESS = 0x0010 | 0x0400
MEM_COMMIT, MEM_PRIVATE = 0x1000, 0x20000
PAGE_GUARD, PAGE_NOACCESS = 0x100, 0x01
READABLE = 0x02 | 0x04 | 0x08 | 0x20 | 0x40 | 0x80
TH32CS_SNAPPROCESS, LIST_MODULES_ALL = 0x02, 0x03
SIZE_T = ctypes.c_size_t


class MBI(Structure):
    _fields_ = [("BaseAddress", ctypes.c_ulonglong), ("AllocationBase", ctypes.c_ulonglong),
                ("AllocationProtect", wt.DWORD), ("__a1", wt.DWORD),
                ("RegionSize", ctypes.c_ulonglong), ("State", wt.DWORD),
                ("Protect", wt.DWORD), ("Type", wt.DWORD), ("__a2", wt.DWORD)]


class MODULEINFO(Structure):
    _fields_ = [("lpBaseOfDll", ctypes.c_void_p), ("SizeOfImage", wt.DWORD),
                ("EntryPoint", ctypes.c_void_p)]


class PE32W(Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", POINTER(ctypes.c_ulong)), ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.VirtualQueryEx.restype = SIZE_T
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, POINTER(MBI), SIZE_T]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, SIZE_T, POINTER(SIZE_T)]
k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.Process32FirstW.argtypes = [wt.HANDLE, POINTER(PE32W)]
k32.Process32NextW.argtypes = [wt.HANDLE, POINTER(PE32W)]
psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, POINTER(wt.HMODULE), wt.DWORD, POINTER(wt.DWORD), wt.DWORD]
psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]
psapi.GetModuleInformation.argtypes = [wt.HANDLE, wt.HMODULE, POINTER(MODULEINFO), wt.DWORD]


def find_fm():
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    try:
        pe = PE32W()
        pe.dwSize = sizeof(PE32W)
        ok = k32.Process32FirstW(snap, byref(pe))
        while ok:
            if pe.szExeFile.lower() in FM_NAMES:
                return pe.th32ProcessID, pe.szExeFile
            ok = k32.Process32NextW(snap, byref(pe))
    finally:
        k32.CloseHandle(snap)
    return None, None


# ---------------------------------------------------------------- roles
# Descriptive role ratings are retained for historical comparisons.
# Active selection and recruitment quality use matchlab.score.
ROLES = {
    "Ball-playing CB": {"Tackling": 3, "Marking": 3, "Heading": 3, "JumpingReach": 2,
                        "Strength": 2, "Positioning": 3, "Composure": 2, "Passing": 3,
                        "Vision": 2, "Concentration": 3, "Decisions": 2, "Pace": 2,
                        "Anticipation": 2, "Bravery": 1},
    "No-nonsense CB": {"Tackling": 3, "Marking": 3, "Heading": 3, "JumpingReach": 3,
                       "Strength": 3, "Positioning": 3, "Concentration": 2, "Bravery": 2,
                       "Aggression": 2, "Pace": 2, "Anticipation": 2},
    "Deep playmaker": {"Passing": 3, "Vision": 3, "Technique": 2, "FirstTouch": 2,
                       "Composure": 3, "Decisions": 3, "Anticipation": 2, "Positioning": 2,
                       "Tackling": 2, "Teamwork": 2, "WorkRate": 1},
    "Box-to-box": {"Stamina": 3, "WorkRate": 3, "Passing": 2, "Tackling": 2,
                   "OffTheBall": 2, "Teamwork": 2, "Determination": 2, "Acceleration": 2,
                   "Pace": 2, "Strength": 2, "LongShots": 1},
    "Winger": {"Crossing": 3, "Dribbling": 3, "Acceleration": 3, "Pace": 3,
               "Agility": 2, "Balance": 2, "Technique": 2, "FirstTouch": 2,
               "Flair": 2, "OffTheBall": 2},
    "Advanced forward": {"Finishing": 3, "OffTheBall": 3, "Acceleration": 3, "Pace": 3,
                         "Composure": 3, "FirstTouch": 2, "Dribbling": 2, "Technique": 2,
                         "Anticipation": 2, "Decisions": 2},
    "Target forward": {"Heading": 3, "JumpingReach": 3, "Strength": 3, "Finishing": 2,
                       "Bravery": 2, "Balance": 2, "FirstTouch": 2, "Composure": 2,
                       "Teamwork": 2, "OffTheBall": 2},
    "Shot-stopper GK": {"Reflexes": 3, "Handling": 3, "OneOnOnes": 3, "Positioning": 3,
                        "Concentration": 3, "Agility": 3, "CommandOfArea": 2,
                        "AerialReach": 2, "Composure": 2, "Anticipation": 2},
    "Sweeper keeper": {"Reflexes": 3, "RushingOut": 3, "OneOnOnes": 3, "Kicking": 3,
                       "Passing": 3, "FirstTouch": 2, "Composure": 3, "Anticipation": 3,
                       "Handling": 2, "Agility": 2, "Positioning": 2},
}
ROLE_POSITIONS = {
    "Ball-playing CB": ["DC"], "No-nonsense CB": ["DC"],
    "Deep playmaker": ["DM", "MC"], "Box-to-box": ["MC", "DM"],
    "Winger": ["AML", "AMR", "ML", "MR"], "Advanced forward": ["ST"],
    "Target forward": ["ST"], "Shot-stopper GK": ["GK"], "Sweeper keeper": ["GK"],
}


def role_score(player, role):
    w = ROLES[role]
    total = sum(player.attributes[a] * k for a, k in w.items())
    return round(total / sum(w.values()), 2)   # weighted mean, on the 1-20 scale


# ------------------------------------------------------- the meta score
def meta_score(player, position):
    """Attribute quality at the requested position, or None for incomplete data."""
    return matchlab.score(player.raw, position)


def position_fit(player, position):
    return meta_score(player, position)


def filter_fails(player):
    """Flag recruitment preferences on displayed attribute levels."""
    out = []
    for attr, (lo, hi) in weights.FILTERS.items():
        v = player.attributes.get(attr)
        if v is None:
            continue
        if lo is not None and v < lo:
            out.append("%s %d, wants %d+" % (attr, v, lo))
        if hi is not None and v > hi:
            out.append("%s %d, wants %d or less" % (attr, v, hi))
    return out


def best_position(player):
    return matchlab.best(player.raw, player.positions)


def best_role(player):
    nat = set(player.natural_positions) or {
        p for p, v in player.positions.items() if v >= 15}
    best, score = None, -1.0
    for role, pos in ROLE_POSITIONS.items():
        if nat and not nat.intersection(pos):
            continue
        s = role_score(player, role)
        if s > score:
            best, score = role, s
    if best is None:
        best = max(ROLES, key=lambda r: role_score(player, r))
        score = role_score(player, best)
    return best, score


# ---------------------------------------------------------------- engine
class Rose:
    def __init__(self):
        self.lock = threading.RLock()
        self.build = None
        self.date_source = "player-record estimate"
        self.pid = None
        self.exe = None
        self.module_base = None
        self.players = []
        self.rosters = None
        self.population = {"men": 0, "women": 0, "unknown": 0}
        self.loaded_at = None
        self.attached_at = None      # when the last FULL sweep happened
        self.sweep_id = 0            # bumped only by a full attach, not by refresh
        self._addrs = []             # every db::ACTUAL_PLAYER address the sweep found
        self._vtable = 0
        self._player_staff_addrs = []
        self.last_refresh = None     # what changed the last time we updated
        self.error = None
        self.game_date = None        # the in-game clock, derived at attach
        self.human_managers = []     # db::HUMAN_NON_PLAYER instances
        self._h = None               # live handle, for lazy manager lookups
        self.rep_curve = {}          # CA -> median reputation, the "market" line
        self._inv = []               # the same curve inverted: reputation -> CA
        self._date_stamps = []       # packed dates seen at record +932
        self.phase = ""              # what attach is doing right now, for the UI
        self.phase_pct = 0           # 0-100 through the current phase
        self.busy = False

    # ------------------------------------------------------------ attach
    def attach(self):
        with self.lock:
            self.error = None
            self.players = []
            self.rosters = None
            self.population = {"men": 0, "women": 0, "unknown": 0}
            self._addrs = []
            self._player_staff_addrs = []
            self.human_managers = []
            self.game_date = None
            self.date_source = "unavailable"
            self.build = None
            self.pid = self.exe = self.module_base = None
            self.loaded_at = self.attached_at = None
            self.busy = True
            self.phase, self.phase_pct = "Looking for Football Manager", 0
            pid, exe = find_fm()
            if not pid:
                self.error = ("Football Manager is not running. Start FM, load your "
                              "save, then press Attach again.")
                self.busy = False
                return False
            h = k32.OpenProcess(PROCESS_ACCESS, False, pid)
            if not h:
                self.error = "Found FM (pid %d) but could not open it for reading." % pid
                self.busy = False
                return False
            try:
                base = self._module_base(h, "game_plugin.dll")
                self.module_base = base
                if not base:
                    self.error = "game_plugin.dll is not loaded yet - is a save open?"
                    return False
                self.phase = "Checking Football Manager build"
                self.build = builds.detect_build(lambda a, n: self._read(h, a, n), base)
                # ONE pass for the player records and every human manager.
                # These used to be five separate sweeps of several gigabytes
                # each, which is what made attach take a minute.
                needles = {
                    "players": ((base + self.build.player_vtable).to_bytes(8, "little"), 8, None),
                    "managers": ((base + self.build.manager_vtable).to_bytes(8, "little"), 8, None),
                }
                if self.build.player_staff_vtable:
                    needle = (base + self.build.player_staff_vtable).to_bytes(8, 'little')
                    needles['player_staff'] = (needle, 8, None)
                found = self._sweep(h, needles, "Scanning the game's memory")

                if not found["players"]:
                    self.error = ("Supported build detected, but no player records found. "
                                  "Load a career save, then press Attach again.")
                    return False
                self.phase, self.phase_pct = "Reading player records", 0
                players = self._parse_players(h, found["players"])
                actual_addrs = [p.address for p in players]
                self._player_staff_addrs = found.get('player_staff', [])
                player_staff = self._read_player_staff(h)
                self._read_names(h, player_staff)
                self._read_contracts(h, player_staff)
                self._read_clubs(h, player_staff)
                players.extend(player_staff)
                builds.validate_players(players)
                if not players:
                    self.error = "Found player records but none of them parsed."
                    return False
                self.pid, self.exe, self.module_base = pid, exe, base
                self.players = self._snapshot_players(h, players)
                self._addrs = actual_addrs
                self._vtable = base + self.build.player_vtable
                self.loaded_at = time.time()
                self.attached_at = self.loaded_at
                self.sweep_id += 1
                self.human_managers = sorted(set(found["managers"]))
                self.phase, self.phase_pct = "Working out the in-game date", 0
                self.game_date = self._read_game_date(h, players)
                self.phase, self.phase_pct = "Fitting the market curve", 90
                self._fit_market()
                self.phase, self.phase_pct = "Ready", 100
                return True
            except builds.UnsupportedBuild as exc:
                self.error = str(exc)
                self.players = []
                self._addrs = []
                self.phase = "Unsupported build or layout"
                return False
            finally:
                self.busy = False
                k32.CloseHandle(h)

    def refresh(self):
        """Re-read the same records without sweeping the heap again.

        Everything Rose Bot shows is a snapshot taken at attach: `players` is a
        list of plain objects copied out of memory, the date is derived then and
        the market curve is fitted then. Nothing updates itself, so after a match
        or a transfer window the numbers are simply old.

        A full attach costs about twelve seconds and almost all of that is the
        sweep - walking several gigabytes of heap looking for the vtable. But the
        record pool does not move, so the addresses found by that sweep stay
        valid, and re-reading 968 bytes at each of them is a fraction of the
        cost. Names are carried across rather than re-resolved, because a name
        is three pointer hops per player and names do not change; wages, clubs,
        values and every attribute are re-read, because those do.

        Records DO die - players retire, regens are created - so each address is
        checked against the vtable before it is trusted, and if too many have
        gone the pool has been reallocated and this falls back to a full attach.
        """
        if not self._addrs or not self.pid:
            return self.attach()
        with self.lock:
            self.busy = True
            self.phase, self.phase_pct = "Re-reading the squad", 0
            t0 = time.time()
            h = k32.OpenProcess(PROCESS_ACCESS, False, self.pid)
            if not h:
                self.busy = False
                return self.attach()
            try:
                base = self._module_base(h, "game_plugin.dll")
                if base != self.module_base or not self.build:
                    return self.attach()
                current_build = builds.detect_build(lambda a, n: self._read(h, a, n), base)
                if current_build != self.build:
                    return self.attach()
                # A later date can introduce newgens and newly loaded players
                # that aren't in the cached addresses. Refresh the population.
                clock = builds.read_game_date(lambda a, n: self._read(h, a, n),
                                              base, current_build)
                if clock is not None and clock != self.game_date:
                    was_date = self.game_date
                    ok = self.attach()
                    if ok:
                        self.last_refresh = {
                            "full": True, "reason": "game date changed",
                            "seconds": round(time.time() - t0, 1),
                            "players": len(self.players), "lost": 0, "new_names": 0,
                            "was": str(was_date) if was_date else None,
                            "now": str(self.game_date),
                            "days": (self.game_date - was_date).days if was_date else None,
                        }
                    return ok
                keep = self._vtable.to_bytes(8, "little")
                person_signature = self.build.player_person_signature(base)
                fresh, alive = [], []
                self._date_stamps = []
                addrs = self._addrs
                i = 0
                while i < len(addrs):
                    j = i
                    while (j + 1 < len(addrs)
                           and addrs[j + 1] - addrs[j] == fm26.RECORD_SIZE):
                        j += 1
                    cnt = j - i + 1
                    blob = self._read(h, addrs[i], cnt * fm26.RECORD_SIZE)
                    if len(blob) == cnt * fm26.RECORD_SIZE:
                        for k in range(cnt):
                            o = k * fm26.RECORD_SIZE
                            if blob[o:o + 8] != keep:
                                continue          # freed, or reused for something else
                            try:
                                pl = fm26.parse_record(
                                    blob[o:o + fm26.RECORD_SIZE], addrs[i + k],
                                    self.build.player_gender_offset, person_signature=person_signature)
                            except ValueError:
                                continue
                            fresh.append(pl)
                            alive.append(addrs[i + k])
                            st = o + fm26.OFF_DATE_STAMP
                            self._date_stamps.append(
                                int.from_bytes(blob[st:st + 4], "little"))
                    i = j + 1
                    self.phase_pct = int(100 * i / max(1, len(addrs)) * 0.6)

                lost = len(addrs) - len(alive)
                if not fresh or lost > len(addrs) * 0.02:
                    # more than one record in fifty gone: the pool moved, so the
                    # addresses cannot be trusted and the sweep has to be redone
                    self.busy = False
                    return self.attach()

                fresh.extend(self._read_player_staff(h))
                builds.validate_players(fresh)

                # names do not change; carrying them over saves three pointer
                # hops per player, which is most of what is left after the sweep
                old_names = {(p.address, p.uid, p.dob): (p.first_name, p.last_name, p.common_name)
                             for p in self.players}
                unnamed = []
                for pl in fresh:
                    got = old_names.get((pl.address, pl.uid, pl.dob))
                    if got:
                        pl.first_name, pl.last_name, pl.common_name = got
                    else:
                        unnamed.append(pl)
                if unnamed:
                    self.phase = "Naming %d new players" % len(unnamed)
                    self._read_names(h, unnamed)

                self.phase, self.phase_pct = "Re-reading contracts", 70
                self._read_contracts(h, fresh)
                self.phase, self.phase_pct = "Resolving clubs", 85
                self._read_clubs(h, fresh)

                was_date = self.game_date
                self.players = self._snapshot_players(h, fresh)
                self._addrs = alive
                self.game_date = self._read_game_date(h, fresh)
                self.phase, self.phase_pct = "Fitting the market curve", 95
                self._fit_market()
                self.loaded_at = time.time()
                self.last_refresh = {
                    "seconds": round(self.loaded_at - t0, 1),
                    "players": len(self.players),
                    "lost": lost,
                    "new_names": len(unnamed),
                    "was": str(was_date) if was_date else None,
                    "now": str(self.game_date) if self.game_date else None,
                    "days": ((self.game_date - was_date).days
                             if (was_date and self.game_date) else None),
                    "full": False,
                }
                self.phase, self.phase_pct = "Ready", 100
                return True
            except builds.UnsupportedBuild as exc:
                self.error = str(exc)
                self.players = []
                self._addrs = []
                self.human_managers = []
                self.game_date = None
                self.phase = "Unsupported build or layout"
                return False
            finally:
                self.busy = False
                k32.CloseHandle(h)

    # ---------------------------------------------------------- heap sweep
    def _regions(self, h):
        """Every committed, readable, private region of the game's heap."""
        out, addr, mbi = [], 0, MBI()
        while addr < 0x7FFFFFFFFFFF:
            if k32.VirtualQueryEx(h, ctypes.c_void_p(addr), byref(mbi), sizeof(mbi)) == 0:
                break
            nxt = mbi.BaseAddress + mbi.RegionSize
            if nxt <= addr:
                break
            if (mbi.State == MEM_COMMIT and mbi.Type == MEM_PRIVATE
                    and (mbi.Protect & 0x04) and not (mbi.Protect & PAGE_GUARD)):
                out.append((mbi.BaseAddress, mbi.RegionSize))
            addr = nxt
        return out

    def _sweep(self, h, needles, phase=""):
        """Walk the heap ONCE looking for every needle at the same time.

        Attach used to make seven separate passes - one for the player vtable,
        four for the manager vtables, two for the candidate date years - and each
        pass re-read several gigabytes. That is what made attach take a minute.
        Reading is the expensive part, matching is nearly free, so everything
        that needs a sweep now shares one.

        needles: {name: (bytes, align, handler or None)}. A handler is called as
        handler(chunk, index, chunk_base) and returns what to record, or None to
        discard; without one the absolute address is recorded.
        """
        regions = self._regions(h)
        total = sum(sz for _, sz in regions) or 1
        done = 0
        found = {k: [] for k in needles}
        for base, size in regions:
            off = 0
            while off < size:
                n = min(64 << 20, size - off)
                data = self._read(h, base + off, n)
                a0 = base + off
                for key, (needle, align, handler) in needles.items():
                    bucket = found[key]
                    i = data.find(needle)
                    while i != -1:
                        if i % align == 0:
                            if handler is None:
                                bucket.append(a0 + i)
                            else:
                                v = handler(data, i, a0)
                                if v is not None:
                                    bucket.append(v)
                        i = data.find(needle, i + 1)
                off += n
                done += n
                if phase:
                    self.phase = phase
                    self.phase_pct = min(99, int(done * 100 / total))
        return found

    def _read_game_date(self, h, players):
        date = builds.read_game_date(lambda a, n: self._read(h, a, n),
                                     self.module_base, self.build)
        if date is not None:
            self.date_source = "live game clock"
            return date
        self.date_source = "player-record estimate"
        return self._date_from_records() or self._find_game_date(h, players)

    def _date_from_records(self):
        """Today's date without scanning anything.

        FM stamps the current date at +932 of the player record - not on every
        record, but on far more of them than any other date, so the mode is the
        answer. In this save 10,437 records carry 2025-06-30 against 1,805 for
        the runner-up, and it agrees exactly with the old whole-heap sweep.
        The values are collected while the records are being parsed, so this
        costs nothing at all and removes a five-second pass over 4.8 GB.

        Returns None if the mode is not convincing, and attach falls back on
        the sweep.
        """
        c = collections.Counter(v for v in self._date_stamps if v)
        if not c:
            return None
        (packed, n), rest = c.most_common(1)[0], c.most_common(2)
        runner_up = rest[1][1] if len(rest) > 1 else 0
        if n < max(200, len(self._date_stamps) * 0.05) or n < runner_up * 2:
            return None
        year, doy = packed >> 16, packed & 0xFFFF
        if not (1990 <= year <= 2200 and 1 <= doy <= 366):
            return None
        try:
            d = dt.date(year, 1, 1) + dt.timedelta(days=doy - 1)
        except ValueError:
            return None
        newest = max((p.dob for p in self.players if p.dob), default=None)
        return d if (newest is None or newest <= d) else None

    def _find_game_date(self, h, players):
        """Work out today's date in the save.

        FM stamps the current date on a per-player structure, so the correct
        packed date occurs about as many times as there are players - far more
        than any other. Contracts bracket the year (nothing expires in the past),
        so only a couple of candidate years need scanning.
        """
        years = sorted(p.contract_expiry.year for p in players
                       if p.contract_expiry and 1990 <= p.contract_expiry.year <= 2200)
        dobs = [p.dob for p in players if p.dob and 1900 <= p.dob.year <= 2200]
        if not years or not dobs:
            return None
        # 1st percentile, not min: one stray contract should not pick the year.
        lo = years[len(years) // 100]
        newest_dob = max(dobs)

        # Both candidate years in a single pass. The handler returns the day of
        # year sitting immediately before the year, which is how FM packs it.
        def day_before(data, i, a0):
            if i >= 2 and (i - 2) % 4 == 0:
                doy = int.from_bytes(data[i - 2:i], "little")
                if 1 <= doy <= 366:
                    return doy
            return None

        needles = {}
        for year in (lo - 1, lo):
            needles[year] = (year.to_bytes(2, "little"), 1, day_before)
        # the day-of-year sits 2 bytes before a 4-byte-aligned packed value
        found = self._sweep(h, needles, "Working out the in-game date")
        best = (0, None)
        for year, doys in found.items():
            if not doys:
                continue
            doy, c = collections.Counter(doys).most_common(1)[0]
            if c > best[0]:
                best = (c, (year, doy))
        if not best[1] or best[0] < 10000:
            return None
        year, doy = best[1]
        try:
            d = dt.date(year, 1, 1) + dt.timedelta(days=doy - 1)
        except ValueError:
            return None
        # Today cannot precede the youngest player's birth. Do not bound it by
        # the earliest contract expiry - expired contracts linger in the data and
        # that check wrongly rejected the correct date.
        return d if newest_dob <= d else None

    # Four HUMAN_NON_PLAYER-ish vtables exist. Only this one has instances whose
    # names and contracts resolve - the other three are sub-object vtables of the
    # same objects, or neighbouring classes, and every manager they turned up was
    # a duplicate or nameless. Each extra needle costs about 7.6 seconds of
    # attach, so scanning all four was 23 seconds spent on nothing.
    HUMAN_VT_PRIMARY = 0x44a5238
    HUMAN_VT_RVAS = (0x44a5238, 0x4485dd8, 0x4486038, 0x44a51e8)

    def _find_managers(self, h):
        """Kept for callers that want managers on their own. attach does not use
        this - it gets the addresses out of the shared sweep instead."""
        if not self.build:
            return []
        needles = {self.build.manager_vtable:
                   ((self.module_base + self.build.manager_vtable).to_bytes(8, "little"), 8, None)}
        found = self._sweep(h, needles, "Finding the human managers")
        out = []
        for v in found.values():
            out.extend(v)
        return sorted(set(out))

    def name_at(self, address):
        h = k32.OpenProcess(PROCESS_ACCESS, False, self.pid)
        if not h:
            return None
        try:
            return fm26.read_name(lambda a, n: self._read(h, a, n), address)
        finally:
            k32.CloseHandle(h)

    def finance(self, team_addr):
        """The club's actual money: transfer budget and wage headroom.

        Rose Bot used to shop against invented yardsticks - a quarter of the
        most valuable player's worth as a "reference fee", the top earner's
        wage times 1.25 as a cap. Those numbers are not the club's money and
        produced targets the club could never sign. These are read from
        db::CLUB_FINANCE; see fm26.py for how the offsets were confirmed.
        """
        h = k32.OpenProcess(PROCESS_ACCESS, False, self.pid) if self.pid else None
        if not h:
            return None
        try:
            rd = lambda a, n: self._read(h, a, n)
            club = int.from_bytes(rd(team_addr + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little")
            if not (0x10000000000 < club < 0x7FF000000000):
                return None
            funds = club_finances.read_finances(rd, club, self.build, self.module_base, managed=True)
            return funds if funds and funds['wage_headroom'] is not None else None
        finally:
            k32.CloseHandle(h)

    def manager_club(self, address):
        """manager -> his employment contract -> the team he manages."""
        h = k32.OpenProcess(PROCESS_ACCESS, False, self.pid)
        if not h:
            return None, None
        try:
            cp = int.from_bytes(self._read(h, address + fm26.OFF_M_CONTRACT, 8) or b"\0" * 8, "little")
            if not (0x10000000000 < cp < 0x7FF000000000):
                return None, None
            team = int.from_bytes(self._read(h, cp + fm26.OFF_MC_TEAM, 8) or b"\0" * 8, "little")
            if not (0x10000000000 < team < 0x7FF000000000):
                return None, None
            club = int.from_bytes(self._read(h, team + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little")
            nm = fm26.read_name(lambda a, n: self._read(h, a, n),
                                club + fm26.OFF_CL_NAME) if club else None
            return team, nm
        finally:
            k32.CloseHandle(h)

    # ------------------------------------------------- generic memory access
    # tactic.py needs to walk arbitrary structures after attach, so give it a
    # handle-per-call reader rather than making it re-implement ctypes.
    def read_at(self, addr, size):
        h = k32.OpenProcess(PROCESS_ACCESS, False, self.pid) if self.pid else None
        if not h:
            return b""
        try:
            return self._read(h, addr, size)
        finally:
            k32.CloseHandle(h)

    def u64(self, addr):
        return int.from_bytes(self.read_at(addr, 8) or b"\0" * 8, "little")

    def scan(self, needle, align=8):
        """Every aligned occurrence of a byte string in the game's private heap."""
        h = k32.OpenProcess(PROCESS_ACCESS, False, self.pid) if self.pid else None
        if not h:
            return []
        out = []
        try:
            addr, mbi = 0, MBI()
            while addr < 0x7FFFFFFFFFFF:
                if k32.VirtualQueryEx(h, ctypes.c_void_p(addr), byref(mbi), sizeof(mbi)) == 0:
                    break
                nxt = mbi.BaseAddress + mbi.RegionSize
                if nxt <= addr:
                    break
                if (mbi.State == MEM_COMMIT and mbi.Type == MEM_PRIVATE
                        and (mbi.Protect & 0x04) and not (mbi.Protect & PAGE_GUARD)):
                    off = 0
                    while off < mbi.RegionSize:
                        n = min(64 << 20, mbi.RegionSize - off)
                        data = self._read(h, mbi.BaseAddress + off, n)
                        i = data.find(needle)
                        while i != -1:
                            if i % align == 0:
                                out.append(mbi.BaseAddress + off + i)
                            i = data.find(needle, i + 1)
                        off += n
                addr = nxt
        finally:
            k32.CloseHandle(h)
        return out

    @property
    def handle(self):
        """Truthy once attached - tactic.py only needs to know it can read."""
        return self.pid

    def _module_base(self, h, name):
        arr = (wt.HMODULE * 2048)()
        need = wt.DWORD()
        if not psapi.EnumProcessModulesEx(h, arr, sizeof(arr), byref(need), LIST_MODULES_ALL):
            return None
        buf = ctypes.create_unicode_buffer(512)
        for i in range(min(need.value // sizeof(wt.HMODULE), 2048)):
            if psapi.GetModuleFileNameExW(h, arr[i], buf, 512):
                if os.path.basename(buf.value).lower() == name:
                    return ctypes.cast(arr[i], ctypes.c_void_p).value
        return None

    def _read(self, h, addr, size):
        buf = ctypes.create_string_buffer(size)
        got = SIZE_T(0)
        if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, byref(got)):
            return buf.raw[: got.value]
        return b""

    def _read_players(self, h, vtable):
        """Convenience wrapper: scan for this vtable, then parse what it found."""
        found = self._sweep(h, {"p": (vtable.to_bytes(8, "little"), 8, None)},
                            "Scanning the game's memory")
        return self._parse_players(h, found["p"])

    def _parse_players(self, h, addrs):
        """Turn a list of db::ACTUAL_PLAYER addresses into Player objects.

        Records sit in contiguous runs, so consecutive addresses one RECORD_SIZE
        apart are read as a single block rather than one call each.
        """
        addrs = sorted(addrs)
        person_signature = self.build.player_person_signature(self.module_base)
        out = []
        self._date_stamps = []
        i = 0
        while i < len(addrs):
            j = i
            while j + 1 < len(addrs) and addrs[j + 1] - addrs[j] == fm26.RECORD_SIZE:
                j += 1
            cnt = j - i + 1
            blob = self._read(h, addrs[i], cnt * fm26.RECORD_SIZE)
            if len(blob) == cnt * fm26.RECORD_SIZE:
                for k in range(cnt):
                    o = k * fm26.RECORD_SIZE
                    try:
                        out.append(fm26.parse_record(blob[o:o + fm26.RECORD_SIZE], addrs[i + k],
                                                     self.build.player_gender_offset, person_signature=person_signature))
                    except ValueError:
                        continue
                    st = o + fm26.OFF_DATE_STAMP
                    self._date_stamps.append(
                        int.from_bytes(blob[st:st + 4], "little"))
            i = j + 1
        self.phase, self.phase_pct = "Reading contracts", 0
        self._read_contracts(h, out)
        self.phase, self.phase_pct = "Reading names", 40
        self._read_names(h, out)
        self.phase, self.phase_pct = "Resolving clubs", 80
        self._read_clubs(h, out)
        return out

    def _snapshot_players(self, handle, players):
        players = self._men_only(players)
        if self.build.roster_offsets:
            self.rosters = rosters.Membership.read(
                lambda addr, size: self._read(handle, addr, size), players, self.build.roster_offsets)
            retained = self.rosters.retained(players)
            self.population['unlisted_team_records'] = len(players) - len(retained)
            return retained
        self.rosters = None
        return players

    def _read_player_staff(self, h):
        """Player/coaches have the same playing fields and a later person subobject."""
        if not self._player_staff_addrs:
            return []
        shift = 896 - 648
        expected = (self.module_base + self.build.player_staff_vtable).to_bytes(8, 'little')
        out = []
        for address in self._player_staff_addrs:
            data = self._read(h, address, fm26.RECORD_SIZE + shift)
            if len(data) != fm26.RECORD_SIZE + shift or data[:8] != expected:
                continue
            player = fm26.parse_record(data[:648] + data[896:], address, self.build.player_gender_offset)
            player.person_shift = shift
            out.append(player)
        return out

    def _men_only(self, players):
        """Scope every consumer before rankings, recruitment or market fitting.

        Keep _addrs as the complete scan population: excluded records are not
        retired records and must not trigger refresh's lost-record fallback.
        """
        self.population = {key: sum(p.gender == key for p in players)
                           for key in ("men", "women")}
        self.population["unknown"] = sum(p.gender not in ("men", "women") for p in players)
        men = [p for p in players if p.gender == "men"]
        if not men:
            raise builds.UnsupportedBuild("No verified men's players found; refusing an unfiltered player pool.")
        return men

    def _read_clubs(self, h, players):
        """Resolve each player's club through +304 -> db::TEAM -> +48 -> db::CLUB.

        Only ~12k distinct teams across 124k players, so resolve each team once.
        """
        cache = {}
        nations = {}
        def read(address, size):
            return self._read(h, address, size)
        for pl in players:
            nation = pl.nation_addr
            if 0x10000000000 < nation < 0x7FF000000000:
                if nation not in nations:
                    code = fm26.read_text(read, nation + fm26.OFF_N_CODE) or ''
                    nations[nation] = code if len(code) == 3 and code.isascii() and code.isalpha() and code.isupper() else None
                pl.nationality_code = nations[nation]
            t = pl.team_addr
            if not (0x10000000000 < t < 0x7FF000000000):
                continue
            if t not in cache:
                club = int.from_bytes(self._read(h, t + fm26.OFF_T_CLUB, 8) or b"\0" * 8, "little")
                comp = int.from_bytes(self._read(h, t + fm26.OFF_T_COMP, 8) or b"\0" * 8, "little")
                nm = None
                full_name = None
                gender = None
                if 0x10000000000 < club < 0x7FF000000000:
                    nm = fm26.read_name(lambda a, n: self._read(h, a, n),
                                        club + fm26.OFF_CL_NAME)
                    if self.build.roster_offsets:
                        full_name = fm26.read_club_display_name(read, club)
                    flag = self._read(h, club + self.build.club_gender_offset, 1)
                    gender = {b"\x00": "men", b"\x01": "women"}.get(flag)
                cache[t] = (nm, full_name, comp, gender)
            pl.club, pl.playing_club_name, pl.comp_addr, club_gender = cache[t]
            if pl.gender is not None and club_gender is not None and pl.gender != club_gender:
                raise builds.UnsupportedBuild("Player and club gender flags disagree; refusing unreliable rankings.")
            if pl.gender is None:
                pl.gender = club_gender

    def _read_names(self, h, players):
        """Resolve first name and surname for every player, from memory."""
        rd = lambda a, n: self._read(h, a, n)
        for pl in players:
            base = pl.address + pl.person_shift
            pl.first_name = fm26.read_name(rd, base + fm26.OFF_FIRST_NAME)
            pl.last_name = fm26.read_name(rd, base + fm26.OFF_LAST_NAME)
            pl.common_name = fm26.read_name(rd, base + fm26.OFF_COMMON_NAME)

    def _read_contracts(self, h, players):
        """Follow +816 to each player's db::FULL_CONTRACT and pull wage + expiry.

        Contracts are pooled, so sort the pointers and bulk-read contiguous runs
        rather than issuing 124k separate reads.
        """
        want = sorted({p.contract_addr for p in players
                       if 0x10000000000 < p.contract_addr < 0x7FF000000000})
        blocks = {}
        i = 0
        while i < len(want):
            j = i
            while (j + 1 < len(want)
                   and want[j + 1] - want[j] == fm26.CONTRACT_SIZE
                   and j - i < 4000):
                j += 1
            span = want[j] - want[i] + fm26.CONTRACT_SIZE
            data = self._read(h, want[i], span)
            if len(data) == span:
                for k in range(i, j + 1):
                    o = want[k] - want[i]
                    blocks[want[k]] = data[o:o + fm26.CONTRACT_SIZE]
            i = j + 1
        for p in players:
            blk = blocks.get(p.contract_addr)
            if blk:
                p.wage, p.contract_expiry = fm26.decode_contract(blk)
                p.contract_team_addr = int.from_bytes(blk[fm26.OFF_C_TEAM:fm26.OFF_C_TEAM + 8], 'little')

    # ------------------------------------------------- the "market" model
    def _fit_market(self):
        """Median reputation for each CA.

        FM prices a player mostly from CA, age and reputation. Reputation is the
        part that lags - a good player at a small club stays cheap until people
        notice. So the gap between a player's reputation and the median
        reputation of players with his CA is a usable proxy for "underpriced",
        and unlike CA/value it is not circular.
        """
        buckets = {}
        for p in self.players:
            # FM27 has uninitialised reputation sentinels (notably 65535).
            # One sparse low-CA bucket containing these previously flattened
            # the monotonic curve and made elite players look almost free.
            if 0 < p.ca <= 200 and 0 < p.reputation_current <= 10000:
                buckets.setdefault(p.ca // 5 * 5, []).append(p.reputation_current)
        raw = {k: statistics.median(v) for k, v in buckets.items() if len(v) >= 20}
        # Force the curve to be non-decreasing. The top CA buckets hold few
        # players, so their medians wobble; left alone that wobble inverts the
        # curve and makes the world's best players look like bargains.
        self.rep_curve = {}
        run = 0.0
        for k in sorted(raw):
            run = max(run, raw[k])
            self.rep_curve[k] = run
        self._inv = []
        for r, c in sorted((v, k) for k, v in self.rep_curve.items()):
            if not self._inv or r > self._inv[-1][0]:
                self._inv.append((r, c))

    def expected_rep(self, ca):
        k = ca // 5 * 5
        if k in self.rep_curve:
            return self.rep_curve[k]
        keys = sorted(self.rep_curve)
        if not keys:
            return 0.0
        return self.rep_curve[min(keys, key=lambda x: abs(x - k))]

    def expected_ca(self, rep):
        """Invert the curve: given this reputation, how good does the world
        think he is? A player who is better than that is underpriced."""
        if not self._inv:
            return 0.0
        lo, hi = 0, len(self._inv) - 1
        # Extrapolate past the ends rather than clamping. Clamping made every
        # player above the curve's top bucket look like a bargain, which is an
        # artefact of the curve, not a fact about the player.
        # Extrapolate past the ends rather than clamping - clamping made every
        # player above the curve's top bucket look like a free bargain. Take the
        # slope over the last few points, not the last two, so one noisy bucket
        # cannot swing it.
        def edge_slope(a, b):
            (r0, c0), (r1, c1) = self._inv[a], self._inv[b]
            return (c1 - c0) / (r1 - r0) if r1 > r0 else 0.0

        if rep <= self._inv[0][0]:
            k = min(5, hi)
            return max(0.0, self._inv[0][1] + (rep - self._inv[0][0]) * edge_slope(0, k))
        if rep >= self._inv[hi][0]:
            k = max(0, hi - 5)
            v = self._inv[hi][1] + (rep - self._inv[hi][0]) * edge_slope(k, hi)
            return max(0.0, min(220.0, v))
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if self._inv[mid][0] <= rep:
                lo = mid
            else:
                hi = mid
        (r0, c0), (r1, c1) = self._inv[lo], self._inv[hi]
        t = (rep - r0) / (r1 - r0) if r1 > r0 else 0.0
        return c0 + t * (c1 - c0)

    # ------------------------------------------------------------ scoring
    PEAK_AGE = development.PEAK_AGE

    def project(self, ca, pa, age):
        """How good he is likely to actually become.

        Two discounts, both deliberate. Time: a 30-year-old will not reach his
        potential ability, an 18-year-old has years to. Credibility: a 100-point
        gap between CA and PA almost never closes, a 15-point gap usually does,
        so a large gap is discounted hard. Without this, every 16-year-old with
        a big PA outranks every real footballer, which is not useful advice.
        """
        return development.project_ability(ca, pa, age, peak_age=self.PEAK_AGE)

    def today(self, fallback_year=2032):
        return self.game_date or dt.date(fallback_year, 6, 30)

    def scored(self, game_year=2032):
        rows = []
        for p in self.players:
            if p.ca <= 0 or p.pa <= 0 or not p.dob:
                continue
            td = self.today(game_year)
            age = development.age_on(p.dob, td)
            if not (14 <= age <= 45):
                continue
            headroom = max(0, p.pa - p.ca)
            projected = self.project(p.ca, p.pa, age)
            market_known = 0 < p.reputation_current <= 10000 and len(self._inv) >= 2
            market_ca = self.expected_ca(p.reputation_current) if market_known else None
            role, rscore = best_role(p)
            meta_pos = best_position(p)
            years_left = None
            if p.contract_expiry:
                years_left = round((p.contract_expiry - td).days / 365.25, 1)
            rows.append({
                "uid": p.uid, "name": p.name, "full_name": p.full_name,
                "club": p.club, "team": p.team_addr, "comp": p.comp_addr,
                # THE identity. FM reuses uids: 937 of 31,332 records in this
                # save share one with another player (0xFFFFFFFF for 35 of them,
                # and blocks of nine for un-named regens), so anything keyed on
                # uid hands one player another player's numbers. The record
                # address is unique by construction.
                "address": p.address,
                "addr": "0x%x" % p.address, "ca": p.ca, "pa": p.pa,
                "age": age, "dob": str(p.dob), "height": p.height_cm,
                "rep": p.reputation_current,
                "rep_expected": int(self.expected_rep(p.ca)),
                "market_ca": round(market_ca, 1) if market_known else None,
                "market_known": market_known,
                "projected": round(projected, 1),
                # what you get, minus what the world thinks it is paying for
                "surplus_now": round(p.ca - market_ca, 1) if market_known else 0,
                "surplus": round(projected - market_ca, 1) if market_known else 0,
                "headroom": headroom,
                "value": p.value or None,
                "wage": p.wage, "expiry": str(p.contract_expiry) if p.contract_expiry else None,
                "years_left": years_left,
                # ability per thousand a week - the affordability question
                "per_1k": round(p.ca / max(p.wage or 0, 1) * 1000, 1) if p.wage else None,
                "role": role, "role_score": rscore,
                "meta": meta_pos[1],
                "meta_pos": meta_pos[0],
                "pressure": p.attributes.get("Pressure"),
                "professionalism": p.attributes.get("Professionalism"),
                "ambition": p.attributes.get("Ambition"),
                "loyalty": p.attributes.get("Loyalty"),
                "injury_prone": p.attributes.get("InjuryProneness"),
                "filter_fails": filter_fails(p),
                "pos": "/".join(p.natural_positions) or "-",
                "positions": p.positions,
            })
        return rows
