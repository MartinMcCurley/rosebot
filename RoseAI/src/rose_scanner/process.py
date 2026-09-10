"""Find fm.exe, open handle, get module base."""

import ctypes
import ctypes.wintypes as wt
import logging
import time
from contextlib import contextmanager
from typing import Generator

import psutil

from .winapi import (
    PROCESS_ACCESS,
    LIST_MODULES_ALL,
    CloseHandle,
    EnumProcessModulesEx,
    GetModuleBaseNameW,
    OpenProcess,
)

log = logging.getLogger(__name__)

FM_PROCESS_NAMES = {"fm.exe", "fm2026.exe", "footballmanager2026.exe"}


def find_fm_process() -> int:
    """Find the FM process and return its PID. Raises RuntimeError if not found."""
    for proc in psutil.process_iter(["pid", "name"]):
        name = (proc.info["name"] or "").lower()
        if name in FM_PROCESS_NAMES:
            log.info("Found FM process: %s (PID %d)", proc.info["name"], proc.info["pid"])
            return proc.info["pid"]
    raise RuntimeError(
        "Football Manager process not found. "
        "Make sure FM is running and this script is run as Administrator."
    )


def open_fm_process(pid: int) -> int:
    """Open process handle with read access. Returns handle (int)."""
    handle = OpenProcess(PROCESS_ACCESS, False, pid)
    if not handle:
        err = ctypes.get_last_error()
        raise RuntimeError(
            f"OpenProcess failed for PID {pid} (error {err}). "
            "Make sure you are running as Administrator."
        )
    return handle


def get_module_base(handle: int, module_name: str = "fm.exe") -> tuple[int, int]:
    """Get the base address and size of a module in the target process.

    Returns (base_address, module_size). Falls back to first module if name not found.
    """
    max_modules = 1024
    module_array = (wt.HMODULE * max_modules)()
    cb_needed = wt.DWORD()

    for attempt in range(2):
        if EnumProcessModulesEx(
            handle,
            module_array,
            ctypes.sizeof(module_array),
            ctypes.byref(cb_needed),
            LIST_MODULES_ALL,
        ):
            break
        if attempt == 0:
            log.debug("EnumProcessModulesEx failed, retrying in 0.1s...")
            time.sleep(0.1)
    else:
        err = ctypes.get_last_error()
        raise RuntimeError(f"EnumProcessModulesEx failed (error {err})")

    count = cb_needed.value // ctypes.sizeof(wt.HMODULE)
    target = module_name.lower()
    name_buf = ctypes.create_unicode_buffer(260)

    for i in range(count):
        mod = module_array[i]
        if GetModuleBaseNameW(handle, mod, name_buf, 260):
            if name_buf.value.lower() == target:
                base = ctypes.cast(mod, ctypes.c_void_p).value or 0
                log.info("Module %s base: 0x%x", module_name, base)
                return base, 0  # size not easily available without GetModuleInformation

    # Fallback: return first module (usually the main executable)
    if count > 0:
        base = ctypes.cast(module_array[0], ctypes.c_void_p).value or 0
        GetModuleBaseNameW(handle, module_array[0], name_buf, 260)
        log.warning(
            "Module '%s' not found, using first module '%s' at 0x%x",
            module_name,
            name_buf.value,
            base,
        )
        return base, 0

    raise RuntimeError("No modules found in target process")


@contextmanager
def open_process(pid: int) -> Generator[int, None, None]:
    """Context manager that opens and closes a process handle."""
    handle = open_fm_process(pid)
    try:
        yield handle
    finally:
        CloseHandle(handle)
