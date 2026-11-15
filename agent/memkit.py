"""Self-contained FM26 process-memory toolkit.

No dependency on rose_scanner so jobs keep working even if the package
is not installed. Requires 64-bit Python on Windows. numpy is optional
but makes the structural scans roughly 50x faster.
"""

import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import sys
import time
from ctypes import POINTER, Structure, byref, sizeof

try:
    import numpy as np
except ImportError:
    np = None

# ---------------------------------------------------------------- constants
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_ACCESS = PROCESS_VM_READ | PROCESS_QUERY_INFORMATION

MEM_COMMIT = 0x1000
MEM_PRIVATE = 0x20000
MEM_MAPPED = 0x40000
MEM_IMAGE = 0x1000000

PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100
_READABLE = 0x02 | 0x04 | 0x08 | 0x20 | 0x40 | 0x80
_WRITABLE = 0x04 | 0x08 | 0x40 | 0x80

LIST_MODULES_ALL = 0x03
TH32CS_SNAPPROCESS = 0x02
SIZE_T = ctypes.c_size_t


class MBI(Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_ulonglong),
        ("AllocationBase", ctypes.c_ulonglong),
        ("AllocationProtect", wt.DWORD),
        ("__a1", wt.DWORD),
        ("RegionSize", ctypes.c_ulonglong),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
        ("__a2", wt.DWORD),
    ]


class MODULEINFO(Structure):
    _fields_ = [
        ("lpBaseOfDll", ctypes.c_void_p),
        ("SizeOfImage", wt.DWORD),
        ("EntryPoint", ctypes.c_void_p),
    ]


class PROCESSENTRY32W(Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wt.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.VirtualQueryEx.restype = SIZE_T
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, POINTER(MBI), SIZE_T]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, SIZE_T, POINTER(SIZE_T)
]
k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
k32.Process32FirstW.argtypes = [wt.HANDLE, POINTER(PROCESSENTRY32W)]
k32.Process32NextW.argtypes = [wt.HANDLE, POINTER(PROCESSENTRY32W)]
k32.IsWow64Process.argtypes = [wt.HANDLE, POINTER(wt.BOOL)]

psapi.EnumProcessModulesEx.argtypes = [
    wt.HANDLE, POINTER(wt.HMODULE), wt.DWORD, POINTER(wt.DWORD), wt.DWORD
]
psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]
psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]
psapi.GetModuleInformation.argtypes = [
    wt.HANDLE, wt.HMODULE, POINTER(MODULEINFO), wt.DWORD
]

FM_NAMES = {"fm.exe", "fm2026.exe", "fm26.exe", "footballmanager2026.exe",
            "fm27.exe", "fm2027.exe", "footballmanager2027.exe"}


# ---------------------------------------------------------------- processes
def list_processes():
    out = []
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == -1 or snap is None:
        return out
    try:
        pe = PROCESSENTRY32W()
        pe.dwSize = sizeof(PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, byref(pe))
        while ok:
            out.append((pe.th32ProcessID, pe.szExeFile))
            ok = k32.Process32NextW(snap, byref(pe))
    finally:
        k32.CloseHandle(snap)
    return out


def find_fm(name_hint=None):
    """Return (pid, exe_name) for the FM process. Raises if not found."""
    procs = list_processes()
    if name_hint:
        for pid, name in procs:
            if name.lower() == name_hint.lower():
                return pid, name
    for pid, name in procs:
        if name.lower() in FM_NAMES:
            return pid, name
    raise RuntimeError(
        "Football Manager process not found. Running processes containing 'fm': "
        + repr([p for p in procs if "fm" in p[1].lower()])
    )


class Proc:
    """An open, readable handle onto a target process."""

    def __init__(self, pid):
        self.pid = pid
        self.h = k32.OpenProcess(PROCESS_ACCESS, False, pid)
        if not self.h:
            raise RuntimeError(
                "OpenProcess failed for PID %d (winerror %d). "
                "Start the agent as Administrator."
                % (pid, ctypes.get_last_error())
            )

    def close(self):
        if self.h:
            k32.CloseHandle(self.h)
            self.h = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ------------------------------------------------------------- modules
    def modules(self):
        arr = (wt.HMODULE * 2048)()
        need = wt.DWORD()
        if not psapi.EnumProcessModulesEx(
            self.h, arr, sizeof(arr), byref(need), LIST_MODULES_ALL
        ):
            raise RuntimeError("EnumProcessModulesEx failed (%d)" % ctypes.get_last_error())
        count = min(need.value // sizeof(wt.HMODULE), 2048)
        buf = ctypes.create_unicode_buffer(512)
        out = []
        for i in range(count):
            mod = arr[i]
            mi = MODULEINFO()
            base = ctypes.cast(mod, ctypes.c_void_p).value or 0
            size = 0
            path = ""
            if psapi.GetModuleInformation(self.h, mod, byref(mi), sizeof(mi)):
                size = mi.SizeOfImage
            if psapi.GetModuleFileNameExW(self.h, mod, buf, 512):
                path = buf.value
            name = os.path.basename(path) if path else "?"
            out.append({"name": name, "base": base, "size": size, "path": path})
        out.sort(key=lambda m: -m["size"])
        return out

    # ------------------------------------------------------------- regions
    def regions(self, types=None, writable_only=False, min_size=0, max_size=None):
        """Enumerate committed readable regions.

        types: iterable of MEM_PRIVATE / MEM_IMAGE / MEM_MAPPED, or None for all.
        """
        out = []
        addr = 0
        mbi = MBI()
        limit = 0x7FFFFFFFFFFF
        while addr < limit:
            if k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), byref(mbi), sizeof(mbi)) == 0:
                break
            nxt = mbi.BaseAddress + mbi.RegionSize
            if nxt <= addr:
                break
            ok = (
                mbi.State == MEM_COMMIT
                and not (mbi.Protect & PAGE_GUARD)
                and not (mbi.Protect & PAGE_NOACCESS)
                and (mbi.Protect & _READABLE)
            )
            if ok and types is not None and mbi.Type not in types:
                ok = False
            if ok and writable_only and not (mbi.Protect & _WRITABLE):
                ok = False
            if ok and mbi.RegionSize < min_size:
                ok = False
            if ok and max_size and mbi.RegionSize > max_size:
                ok = False
            if ok:
                out.append(
                    {
                        "base": mbi.BaseAddress,
                        "size": mbi.RegionSize,
                        "protect": mbi.Protect,
                        "type": mbi.Type,
                    }
                )
            addr = nxt
        return out

    # ---------------------------------------------------------------- read
    def read(self, address, size):
        """Read `size` bytes. Returns b'' on failure (never raises)."""
        buf = ctypes.create_string_buffer(size)
        got = SIZE_T(0)
        if k32.ReadProcessMemory(
            self.h, ctypes.c_void_p(address), buf, size, byref(got)
        ):
            return buf.raw[: got.value]
        if got.value:
            return buf.raw[: got.value]
        return b""

    def read_safe(self, address, size, page=0x1000):
        """Read with page-by-page fallback; missing pages become zeros."""
        data = self.read(address, size)
        if len(data) == size:
            return data
        out = bytearray()
        for off in range(0, size, page):
            n = min(page, size - off)
            chunk = self.read(address + off, n)
            out.extend(chunk if len(chunk) == n else b"\x00" * n)
        return bytes(out)

    def u8(self, a):
        d = self.read(a, 1)
        return d[0] if d else None

    def u16(self, a):
        d = self.read(a, 2)
        return int.from_bytes(d, "little") if len(d) == 2 else None

    def u32(self, a):
        d = self.read(a, 4)
        return int.from_bytes(d, "little") if len(d) == 4 else None

    def i32(self, a):
        d = self.read(a, 4)
        return int.from_bytes(d, "little", signed=True) if len(d) == 4 else None

    def u64(self, a):
        d = self.read(a, 8)
        return int.from_bytes(d, "little") if len(d) == 8 else None

    # -------------------------------------------------------------- chunks
    def iter_chunks(self, regions, chunk=16 << 20, overlap=0x400):
        """Yield (address, bytes) covering every region, in manageable slices."""
        for r in regions:
            base, size = r["base"], r["size"]
            off = 0
            while off < size:
                n = min(chunk, size - off)
                take = min(n + overlap, size - off)
                data = self.read(base + off, take)
                if len(data) < take:
                    data = self.read_safe(base + off, take)
                if data:
                    yield base + off, data
                off += n


# ------------------------------------------------------------------ search
def find_needle(data, needle, align=1):
    """All offsets of `needle` in `data`, optionally alignment-filtered."""
    out = []
    i = data.find(needle)
    while i != -1:
        if align == 1 or i % align == 0:
            out.append(i)
        i = data.find(needle, i + 1)
    return out


_RUN_CACHE = {}


def find_runs(data, lo, hi, min_len, stride=1):
    """Offsets/lengths of maximal runs of bytes in [lo, hi].

    Uses the re module, which is C-speed, so this needs no numpy and runs at
    a few hundred MB/s. `stride` > 1 matches an interleaved array instead:
    stride=2 matches value,0x00,value,0x00,... (a uint16 array of small values),
    and the returned length is the number of ELEMENTS, not bytes.
    """
    key = (lo, hi, min_len, stride)
    rx = _RUN_CACHE.get(key)
    if rx is None:
        cls = b"[" + re.escape(bytes([lo])) + b"-" + re.escape(bytes([hi])) + b"]"
        if stride == 1:
            pat = cls + b"{" + str(min_len).encode() + b",}"
        else:
            unit = b"(?:" + cls + (b"\\x00" * (stride - 1)) + b")"
            pat = unit + b"{" + str(min_len).encode() + b",}"
        rx = re.compile(pat, re.DOTALL)
        _RUN_CACHE[key] = rx
    out = []
    for m in rx.finditer(data):
        s, e = m.span()
        out.append((s, (e - s) // stride))
    return out


def find_runs_np(data, lo, hi, min_len):
    """numpy variant, kept for when numpy is present (marginally faster)."""
    if np is None:
        return find_runs(data, lo, hi, min_len)
    a = np.frombuffer(data, dtype=np.uint8)
    m = (a >= lo) & (a <= hi)
    if not m.any():
        return []
    d = np.diff(m.view(np.int8))
    starts = (np.flatnonzero(d == 1) + 1).tolist()
    ends = (np.flatnonzero(d == -1) + 1).tolist()
    if m[0]:
        starts.insert(0, 0)
    if m[-1]:
        ends.append(len(a))
    return [(s, e - s) for s, e in zip(starts, ends) if e - s >= min_len]


# ------------------------------------------------------------------- utils
def hexdump(data, base=0, width=16):
    lines = []
    for off in range(0, len(data), width):
        chunk = data[off : off + width]
        hx = " ".join("%02x" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append("%016x  %-*s  |%s|" % (base + off, width * 3, hx, asc))
    return "\n".join(lines)


def utf16(s):
    return s.encode("utf-16-le")


def utf8(s):
    return s.encode("utf-8")


def jdump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, default=str)
    return path


RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
