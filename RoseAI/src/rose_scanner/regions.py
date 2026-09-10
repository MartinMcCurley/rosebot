"""Enumerate readable committed memory regions."""

import ctypes
import logging

from .types import MemoryRegion
from .winapi import (
    MEM_COMMIT,
    MEMORY_BASIC_INFORMATION,
    SIZE_T,
    ReadProcessMemory,
    VirtualQueryEx,
    is_readable,
)

log = logging.getLogger(__name__)

# Scan up to 128 TB (typical user-mode limit on 64-bit Windows)
MAX_ADDRESS = 0x7FFFFFFFFFFF


def enumerate_regions(handle: int) -> list[MemoryRegion]:
    """Walk the address space and return all readable committed regions."""
    regions: list[MemoryRegion] = []
    address = 0
    mbi = MEMORY_BASIC_INFORMATION()
    mbi_size = ctypes.sizeof(mbi)

    while address < MAX_ADDRESS:
        result = VirtualQueryEx(handle, address, ctypes.byref(mbi), mbi_size)
        if result == 0:
            break

        if mbi.State == MEM_COMMIT and is_readable(mbi.Protect):
            regions.append(
                MemoryRegion(
                    base_address=mbi.BaseAddress or 0,
                    size=mbi.RegionSize,
                    protect=mbi.Protect,
                    type=mbi.Type,
                )
            )

        # Advance past this region
        next_addr = (mbi.BaseAddress or 0) + mbi.RegionSize
        if next_addr <= address:
            break
        address = next_addr

    log.info(
        "Found %d readable regions, total %.1f MB",
        len(regions),
        sum(r.size for r in regions) / (1024 * 1024),
    )
    return regions


def read_region(handle: int, region: MemoryRegion) -> bytes:
    """Read the full contents of a memory region. Returns bytes (may be shorter on partial read)."""
    buf = ctypes.create_string_buffer(region.size)
    bytes_read = SIZE_T(0)
    ok = ReadProcessMemory(
        handle,
        region.base_address,
        buf,
        region.size,
        ctypes.byref(bytes_read),
    )
    if ok:
        return buf.raw[: bytes_read.value]
    # Partial read: try smaller chunks
    return _read_partial(handle, region)


def _read_partial(handle: int, region: MemoryRegion) -> bytes:
    """Fall back to page-by-page reading for regions that fail full reads."""
    page_size = 4096
    result = bytearray()
    bytes_read = SIZE_T(0)

    for offset in range(0, region.size, page_size):
        chunk_size = min(page_size, region.size - offset)
        buf = ctypes.create_string_buffer(chunk_size)
        addr = region.base_address + offset
        ok = ReadProcessMemory(handle, addr, buf, chunk_size, ctypes.byref(bytes_read))
        if ok:
            result.extend(buf.raw[: bytes_read.value])
        else:
            result.extend(b"\x00" * chunk_size)

    return bytes(result)


def read_bytes(handle: int, address: int, size: int) -> bytes:
    """Read `size` bytes from `address` in the target process."""
    buf = ctypes.create_string_buffer(size)
    bytes_read = SIZE_T(0)
    ok = ReadProcessMemory(handle, address, buf, size, ctypes.byref(bytes_read))
    if not ok:
        raise OSError(f"ReadProcessMemory failed at 0x{address:x} (size={size})")
    return buf.raw[: bytes_read.value]
