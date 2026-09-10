"""CLI entry point for the memory scanner."""

import argparse
import json
import logging
import sys
from pathlib import Path

from .types import CandidateSet, InspectWindow

STATE_FILE = Path(".scan_state.json")


def cmd_attach(args: argparse.Namespace) -> None:
    from .process import find_fm_process, get_module_base, open_process

    pid = find_fm_process()
    print(f"FM process found: PID {pid}")
    with open_process(pid) as handle:
        base, _ = get_module_base(handle)
        print(f"Module base: 0x{base:x}")


def cmd_scan(args: argparse.Namespace) -> None:
    from .process import find_fm_process, get_module_base, open_process
    from .scanner import scan_process

    pid = find_fm_process()
    print(f"FM process found: PID {pid}")

    with open_process(pid) as handle:
        base, _ = get_module_base(handle)
        print(f"Module base: 0x{base:x}")
        print(f"Scanning for value {args.value} (width={args.width})...")

        candidates = scan_process(handle, args.value, args.width, pid=pid, fm_base=base)

    print(f"Found {len(candidates.addresses)} candidates")
    _save_state(candidates)
    print(f"State saved to {STATE_FILE}")


def cmd_filter(args: argparse.Namespace) -> None:
    from .process import open_process
    from .scanner import filter_scan

    candidates = _load_state()
    print(
        f"Loaded {len(candidates.addresses)} candidates "
        f"(last value: {candidates.value}, PID: {candidates.pid})"
    )

    with open_process(candidates.pid) as handle:
        updated = filter_scan(handle, candidates, args.new_value)

    print(f"Filtered: {len(candidates.addresses)} -> {len(updated.addresses)} candidates")

    if len(updated.addresses) <= 20:
        for addr in updated.addresses:
            print(f"  0x{addr:x}")

    _save_state(updated)
    print(f"State saved to {STATE_FILE}")


def cmd_inspect(args: argparse.Namespace) -> None:
    from .process import open_process
    from .regions import read_bytes

    candidates = _load_state()
    address = int(args.address, 16) if isinstance(args.address, str) else args.address
    half = args.bytes // 2

    with open_process(candidates.pid) as handle:
        start = max(0, address - half)
        try:
            raw = read_bytes(handle, start, args.bytes)
        except OSError:
            print(
                f"Cannot read memory at 0x{address:x} ({args.bytes} bytes) -- "
                "address may be inaccessible."
            )
            return

    window = InspectWindow(
        address=address,
        bytes_before=address - start,
        bytes_after=half,
        raw=raw,
    )
    print(f"Memory around 0x{address:x} ({args.bytes} bytes):\n")
    print("Hex view:")
    print(window.render_hex())
    print(f"\nInteger view (width={candidates.width}):")
    print(window.render_ints(candidates.width))

    for w in (1, 2, 4):
        print(f"\nUnsigned neighbors (width={w}):")
        print(window.render_unsigned_neighbors(w))


def cmd_save(args: argparse.Namespace) -> None:
    from .offsets import add_offset
    from .process import open_process
    from .scanner import read_value

    candidates = _load_state()
    address = int(args.address, 16) if isinstance(args.address, str) else args.address

    with open_process(candidates.pid) as handle:
        current = read_value(handle, address, args.width)

    add_offset(args.name, address, args.width, current)
    print(f"Saved '{args.name}': 0x{address:x} = {current} (width={args.width})")


def cmd_verify(args: argparse.Namespace) -> None:
    from .offsets import load_offsets
    from .process import find_fm_process, open_process
    from .scanner import read_value

    entries = load_offsets()
    if not entries:
        print("No saved offsets found.")
        return

    pid = find_fm_process()
    with open_process(pid) as handle:
        for name, entry in entries.items():
            addr = int(entry.address, 16)
            try:
                current = read_value(handle, addr, entry.width)
                match = "OK" if current == entry.last_value else f"CHANGED ({entry.last_value} -> {current})"
                print(f"  {name}: 0x{addr:x} = {current} [{match}]")
            except OSError:
                print(f"  {name}: 0x{addr:x} = UNREADABLE")


def _save_state(candidates: CandidateSet) -> None:
    STATE_FILE.write_text(
        json.dumps(candidates.to_dict(), indent=2) + "\n",
        encoding="utf-8",
    )


def _load_state() -> CandidateSet:
    if not STATE_FILE.exists():
        print(f"No scan state found ({STATE_FILE}). Run 'scan' first.", file=sys.stderr)
        sys.exit(1)
    raw = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return CandidateSet.from_dict(raw)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="rose-scanner",
        description="FM26 memory scanner for reading player attributes",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable debug logging"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # attach
    sub.add_parser("attach", help="Find fm.exe and print PID + module base")

    # scan
    p_scan = sub.add_parser("scan", help="Initial value scan")
    p_scan.add_argument("value", type=int, help="Value to scan for")
    p_scan.add_argument("--width", type=int, default=1, choices=[1, 2, 4], help="Byte width")

    # filter
    p_filter = sub.add_parser("filter", help="Filter candidates by new value")
    p_filter.add_argument("new_value", type=int, help="New value to filter for")

    # inspect
    p_inspect = sub.add_parser("inspect", help="Hex dump around an address")
    p_inspect.add_argument("address", help="Address to inspect (hex)")
    p_inspect.add_argument("--bytes", type=int, default=64, help="Number of bytes to show")

    # save
    p_save = sub.add_parser("save", help="Save a discovered address")
    p_save.add_argument("name", help="Name for the offset (e.g. 'Haaland/Pace')")
    p_save.add_argument("address", help="Address (hex)")
    p_save.add_argument("--width", type=int, default=1, choices=[1, 2, 4])

    # verify
    sub.add_parser("verify", help="Re-read all saved offsets")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    dispatch = {
        "attach": cmd_attach,
        "scan": cmd_scan,
        "filter": cmd_filter,
        "inspect": cmd_inspect,
        "save": cmd_save,
        "verify": cmd_verify,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
