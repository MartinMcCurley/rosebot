"""Read every FM26 player live from process memory.

    python -m rose_scanner.live                 # summary + top 20 by CA
    python -m rose_scanner.live --uid 2002131583
    python -m rose_scanner.live --csv out.csv

Finds db::ACTUAL_PLAYER instances by their vtable pointer and parses each
968-byte record with fm26.parse_record. See fm26.py for how the vtable is
derived from RTTI, and agent/jobs/job05_vtables.py to recover it after a patch.
"""

from __future__ import annotations

import argparse
import csv
import sys

from . import fm26
from .builds import detect_build, validate_players, UnsupportedBuild
from .process import find_fm_process, get_module_base, open_process
from .regions import enumerate_regions, read_region
from .winapi import MEM_COMMIT

# Recover with job05_vtables.py after an FM update; it is module-relative so it
# survives ASLR but not a patch.
VTABLE_RVA = 0x4509828          # game_plugin.dll + this = db::ACTUAL_PLAYER vtable


def find_players(handle: int, vtable: int) -> list[fm26.Player]:
    needle = vtable.to_bytes(8, "little")
    addrs: list[int] = []
    for region in enumerate_regions(handle):
        if not (region.protect & 0x04):          # PAGE_READWRITE only
            continue
        data = read_region(handle, region)
        i = data.find(needle)
        while i != -1:
            if i % 8 == 0:
                addrs.append(region.base_address + i)
            i = data.find(needle, i + 1)
    addrs.sort()

    players: list[fm26.Player] = []
    i = 0
    while i < len(addrs):
        j = i
        while j + 1 < len(addrs) and addrs[j + 1] - addrs[j] == fm26.RECORD_SIZE:
            j += 1
        count = j - i + 1
        blob = _read(handle, addrs[i], count * fm26.RECORD_SIZE)
        if len(blob) == count * fm26.RECORD_SIZE:
            for k in range(count):
                off = k * fm26.RECORD_SIZE
                players.append(
                    fm26.parse_record(blob[off:off + fm26.RECORD_SIZE], addrs[i + k])
                )
        i = j + 1
    return players


def _read(handle, address, size):
    import ctypes
    from .winapi import ReadProcessMemory, SIZE_T
    buf = ctypes.create_string_buffer(size)
    got = SIZE_T(0)
    if ReadProcessMemory(handle, address, buf, size, ctypes.byref(got)):
        return buf.raw[: got.value]
    return b""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read FM26 / FM27 players from memory")
    ap.add_argument("--uid", type=int, help="show one player in full")
    ap.add_argument("--csv", help="write every player to this CSV")
    ap.add_argument("--top", type=int, default=20, help="how many to list by CA")
    args = ap.parse_args(argv)

    pid = find_fm_process()
    with open_process(pid) as handle:
        base, _ = get_module_base(handle, fm26.MODULE)
        if not base:
            print("game_plugin.dll not found", file=sys.stderr)
            return 1
        try:
            build = detect_build(lambda a, n: _read(handle, a, n), base)
        except UnsupportedBuild as exc:
            print(str(exc), file=sys.stderr)
            return 1
        vtable = base + build.player_vtable
        print(build.name)
        print("%s @ 0x%x   vtable 0x%x" % (fm26.MODULE, base, vtable))
        players = find_players(handle, vtable)
        try:
            validate_players(players)
        except UnsupportedBuild as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print("found %d %s records\n" % (len(players), fm26.CLASS))
        if not players:
            print("No records. The vtable RVA is per-build - re-run "
                  "agent/jobs/job05_vtables.py after an FM patch.", file=sys.stderr)
            return 1

        if args.uid:
            hit = next((p for p in players if p.uid == args.uid), None)
            if not hit:
                print("uid %d not found" % args.uid, file=sys.stderr)
                return 1
            print("uid %d  CA %d  PA %d  DOB %s  %dcm"
                  % (hit.uid, hit.ca, hit.pa, hit.dob, hit.height_cm))
            print("positions: %s"
                  % ", ".join("%s %d" % (k, v) for k, v in hit.positions.items() if v > 1))
            for name in fm26.ATTRIBUTES:
                print("  %-18s %2d   (raw %3d)" % (name, hit.attributes[name], hit.raw[name]))
            return 0

        if args.csv:
            with open(args.csv, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["uid", "address", "ca", "pa", "dob", "height_cm",
                            "rep_home", "rep_current", "rep_world"]
                           + fm26.POSITIONS
                           + [n + "_raw" for n in fm26.ATTRIBUTES]
                           + fm26.ATTRIBUTES)
                for p in players:
                    w.writerow([p.uid, "0x%x" % p.address, p.ca, p.pa, p.dob, p.height_cm,
                                p.reputation_home, p.reputation_current, p.reputation_world]
                               + [p.positions[k] for k in fm26.POSITIONS]
                               + [p.raw[n] for n in fm26.ATTRIBUTES]
                               + [p.attributes[n] for n in fm26.ATTRIBUTES])
            print("wrote %s" % args.csv)

        print("top %d by Current Ability:" % args.top)
        for p in sorted(players, key=lambda x: -x.ca)[: args.top]:
            print("  uid %-12d CA %3d PA %3d  %-10s dob %s"
                  % (p.uid, p.ca, p.pa, "/".join(p.natural_positions) or "-", p.dob))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
