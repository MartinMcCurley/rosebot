"""Win32 ctypes declarations for memory reading."""

import ctypes
import ctypes.wintypes as wt
from ctypes import POINTER, Structure, byref, sizeof

# --- Constants ---
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_ACCESS = PROCESS_VM_READ | PROCESS_QUERY_INFORMATION

MEM_COMMIT = 0x1000

PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100

# Readable protection flags
PAGE_READONLY = 0x02
PAGE_READWRITE = 0x04
PAGE_WRITECOPY = 0x08
PAGE_EXECUTE_READ = 0x20
PAGE_EXECUTE_READWRITE = 0x40
PAGE_EXECUTE_WRITECOPY = 0x80

_READABLE_FLAGS = (
    PAGE_READONLY
    | PAGE_READWRITE
    | PAGE_WRITECOPY
    | PAGE_EXECUTE_READ
    | PAGE_EXECUTE_READWRITE
    | PAGE_EXECUTE_WRITECOPY
)

LIST_MODULES_ALL = 0x03

SIZE_T = ctypes.c_size_t


# --- Structures ---
class MEMORY_BASIC_INFORMATION(Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wt.DWORD),
        ("RegionSize", SIZE_T),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
    ]


# --- Kernel32 ---
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

OpenProcess = kernel32.OpenProcess
OpenProcess.restype = wt.HANDLE
OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]

CloseHandle = kernel32.CloseHandle
CloseHandle.restype = wt.BOOL
CloseHandle.argtypes = [wt.HANDLE]

VirtualQueryEx = kernel32.VirtualQueryEx
VirtualQueryEx.restype = SIZE_T
VirtualQueryEx.argtypes = [
    wt.HANDLE,
    ctypes.c_void_p,
    POINTER(MEMORY_BASIC_INFORMATION),
    SIZE_T,
]

ReadProcessMemory = kernel32.ReadProcessMemory
ReadProcessMemory.restype = wt.BOOL
ReadProcessMemory.argtypes = [
    wt.HANDLE,
    ctypes.c_void_p,
    ctypes.c_void_p,
    SIZE_T,
    POINTER(SIZE_T),
]

# --- Psapi ---
psapi = ctypes.WinDLL("psapi", use_last_error=True)

EnumProcessModulesEx = psapi.EnumProcessModulesEx
EnumProcessModulesEx.restype = wt.BOOL
EnumProcessModulesEx.argtypes = [
    wt.HANDLE,
    POINTER(wt.HMODULE),
    wt.DWORD,
    POINTER(wt.DWORD),
    wt.DWORD,
]

GetModuleBaseNameW = psapi.GetModuleBaseNameW
GetModuleBaseNameW.restype = wt.DWORD
GetModuleBaseNameW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]

GetModuleFileNameExW = psapi.GetModuleFileNameExW
GetModuleFileNameExW.restype = wt.DWORD
GetModuleFileNameExW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]


# --- Helpers ---
def is_readable(protect: int) -> bool:
    """Check if a memory protection flag indicates readable, non-guarded memory."""
    if protect & PAGE_GUARD:
        return False
    if protect & PAGE_NOACCESS:
        return False
    return bool(protect & _READABLE_FLAGS)
