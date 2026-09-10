"""Shared dataclasses for the memory scanner."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MemoryRegion:
    base_address: int
    size: int
    protect: int
    type: int


@dataclass
class ScanResult:
    address: int
    value: int
    width: int


@dataclass
class CandidateSet:
    value: int
    width: int
    addresses: list[int]
    scan_time: str
    pid: int
    fm_base: int
    region_count: int

    def to_dict(self) -> dict:
        return {
            "value": self.value,
            "width": self.width,
            "addresses": [hex(a) for a in self.addresses],
            "scan_time": self.scan_time,
            "pid": self.pid,
            "fm_base": hex(self.fm_base),
            "region_count": self.region_count,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CandidateSet":
        return cls(
            value=d["value"],
            width=d["width"],
            addresses=[int(a, 16) for a in d["addresses"]],
            scan_time=d["scan_time"],
            pid=d["pid"],
            fm_base=int(d["fm_base"], 16),
            region_count=d["region_count"],
        )


@dataclass
class InspectWindow:
    address: int
    bytes_before: int
    bytes_after: int
    raw: bytes = field(default_factory=bytes, repr=False)

    def render_hex(self) -> str:
        lines = []
        offset = self.address - self.bytes_before
        for i in range(0, len(self.raw), 16):
            chunk = self.raw[i : i + 16]
            hex_part = " ".join(f"{b:02x}" for b in chunk)
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            addr = offset + i
            marker = " <--" if self.bytes_before <= i < self.bytes_before + 1 else ""
            lines.append(f"  {addr:016x}  {hex_part:<48s}  {ascii_part}{marker}")
        return "\n".join(lines)

    def render_ints(self, width: int = 1) -> str:
        lines = []
        offset = self.address - self.bytes_before
        for i in range(0, len(self.raw) - width + 1, width):
            val = int.from_bytes(self.raw[i : i + width], "little")
            addr = offset + i
            marker = " <--" if i == self.bytes_before else ""
            lines.append(f"  {addr:016x}  {val:>5d}{marker}")
        return "\n".join(lines)

    def render_unsigned_neighbors(self, width: int = 1) -> str:
        lines = []
        offset = self.address - self.bytes_before
        hex_digits = width * 2
        for i in range(0, len(self.raw) - width + 1, width):
            val = int.from_bytes(self.raw[i : i + width], "little")
            addr = offset + i
            marker = " <--" if i == self.bytes_before else ""
            lines.append(f"  {addr:016x}  {val:>10d}  0x{val:0{hex_digits}x}{marker}")
        return "\n".join(lines)


@dataclass
class PointerChain:
    base_module: str
    offsets: list[int]


@dataclass
class OffsetEntry:
    name: str
    address: str  # hex string
    width: int
    last_value: int
    game_version: str = ""
    pointer_chain: Optional[PointerChain] = None
