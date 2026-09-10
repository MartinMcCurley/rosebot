"""Memory value scanner: initial scan + filter scan."""

import logging
from datetime import datetime, timezone

from .regions import enumerate_regions, read_bytes, read_region
from .types import CandidateSet, ScanResult

log = logging.getLogger(__name__)


# --- Pure Python layer (unit-testable, no WinAPI) ---


def scan_region(buffer: bytes, base_addr: int, value: int, width: int) -> list[ScanResult]:
    """Scan a byte buffer for all occurrences of `value` at the given width.

    Args:
        buffer: Raw memory bytes to scan.
        base_addr: The virtual address corresponding to buffer[0].
        value: The integer value to search for.
        width: Byte width (1, 2, or 4).

    Returns:
        List of ScanResult for each match.
    """
    results = []
    target = value.to_bytes(width, "little")

    if width == 1:
        # Fast path for single-byte scan
        target_byte = target[0]
        start = 0
        while True:
            idx = buffer.find(target_byte, start)
            if idx == -1:
                break
            results.append(ScanResult(address=base_addr + idx, value=value, width=width))
            start = idx + 1
    else:
        # Multi-byte scan
        start = 0
        while True:
            idx = buffer.find(target, start)
            if idx == -1:
                break
            results.append(ScanResult(address=base_addr + idx, value=value, width=width))
            start = idx + 1

    return results


# --- Process layer (calls WinAPI) ---


def scan_process(
    handle: int,
    value: int,
    width: int = 1,
    pid: int = 0,
    fm_base: int = 0,
) -> CandidateSet:
    """Scan all readable memory regions for a value.

    Returns a CandidateSet with all matching addresses and session metadata.
    """
    regions = enumerate_regions(handle)
    all_addresses: list[int] = []
    scanned = 0

    for i, region in enumerate(regions):
        buf = read_region(handle, region)
        if not buf:
            continue
        matches = scan_region(buf, region.base_address, value, width)
        all_addresses.extend(r.address for r in matches)
        scanned += 1

        if (i + 1) % 500 == 0:
            log.info(
                "Progress: %d/%d regions, %d matches so far",
                i + 1,
                len(regions),
                len(all_addresses),
            )

    log.info(
        "Scan complete: %d matches across %d regions",
        len(all_addresses),
        scanned,
    )

    return CandidateSet(
        value=value,
        width=width,
        addresses=all_addresses,
        scan_time=datetime.now(timezone.utc).isoformat(),
        pid=pid,
        fm_base=fm_base,
        region_count=len(regions),
    )


def filter_scan(handle: int, candidates: CandidateSet, new_value: int) -> CandidateSet:
    """Re-read each candidate address and keep only those matching new_value."""
    surviving: list[int] = []

    for addr in candidates.addresses:
        try:
            raw = read_bytes(handle, addr, candidates.width)
            current = int.from_bytes(raw, "little")
            if current == new_value:
                surviving.append(addr)
        except OSError:
            # Address no longer readable, discard
            continue

    log.info(
        "Filter: %d -> %d candidates (looking for %d)",
        len(candidates.addresses),
        len(surviving),
        new_value,
    )

    return CandidateSet(
        value=new_value,
        width=candidates.width,
        addresses=surviving,
        scan_time=datetime.now(timezone.utc).isoformat(),
        pid=candidates.pid,
        fm_base=candidates.fm_base,
        region_count=candidates.region_count,
    )


def read_value(handle: int, address: int, width: int) -> int:
    """Read a single integer value from the target process."""
    raw = read_bytes(handle, address, width)
    return int.from_bytes(raw, "little")
