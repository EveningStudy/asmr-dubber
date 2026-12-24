"""Which other programs hold video memory.

``nvidia-smi`` cannot attribute memory to a process on Windows, so this reads the
performance counters behind Task Manager.  A process's "Dedicated Usage" is not used:
it can keep growing long after the memory was returned (an idle wallpaper program was
seen at 9.3 GB while the whole card held 1.7 GB).  "Local Usage" matches the card total.
Everything here is best effort: without the counters there is nothing to report.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from collections import defaultdict
from pathlib import Path, PureWindowsPath
from typing import NamedTuple

from .platforms import portable_home

GIB = 1024**3
NOTICEABLE = GIB
# Less free memory than this slows the local dubbing models down or makes them fail.
COMFORTABLE_FREE_GB = 7.0
VRAM_BUSY = (
    "{program} 正在占用 {used} GB 显存，只剩约 {free} GB。"
    "显存不够时会明显变慢，甚至报错；建议先关掉它再开始。"
)
# Closing these is not an option for the user.
SYSTEM_PROGRAMS = {"dwm.exe", "csrss.exe", "explorer.exe", "winlogon.exe"}
_INSTANCE = re.compile(r"pid_(\d+)_luid_(0x[0-9A-Fa-f]+_0x[0-9A-Fa-f]+)")
_CARD = re.compile(r"0x[0-9A-Fa-f]+_0x[0-9A-Fa-f]+")
logger = logging.getLogger(__name__)


class Usage(NamedTuple):
    program: str
    bytes: int


def _counter_values(path: str) -> dict[str, int]:
    """Current value of every instance of one wildcard performance counter."""
    assert sys.platform == "win32"
    import ctypes
    from ctypes import wintypes

    class Value(ctypes.Structure):
        _fields_ = [("status", wintypes.DWORD), ("large", ctypes.c_longlong)]

    class Item(ctypes.Structure):
        _fields_ = [("name", wintypes.LPWSTR), ("value", Value)]

    pdh = ctypes.WinDLL("pdh")
    query, counter = wintypes.HANDLE(), wintypes.HANDLE()
    if pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)):
        return {}
    try:
        if pdh.PdhAddEnglishCounterW(query, path, 0, ctypes.byref(counter)):
            return {}
        if pdh.PdhCollectQueryData(query):
            return {}
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        large = 0x00000400
        pdh.PdhGetFormattedCounterArrayW(
            counter, large, ctypes.byref(size), ctypes.byref(count), None
        )
        if not size.value:
            return {}
        buffer = ctypes.create_string_buffer(size.value)
        if pdh.PdhGetFormattedCounterArrayW(
            counter, large, ctypes.byref(size), ctypes.byref(count), buffer
        ):
            return {}
        items = ctypes.cast(buffer, ctypes.POINTER(Item))
        return {str(items[i].name): int(items[i].value.large) for i in range(count.value)}
    finally:
        pdh.PdhCloseQuery(query)


def _program_path(pid: int) -> str:
    assert sys.platform == "win32"
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        done = kernel.QueryFullProcessImageNameW(
            wintypes.HANDLE(handle), 0, buffer, ctypes.byref(size)
        )
        return buffer.value if done else ""
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def _is_ours(path: str) -> bool:
    program = Path(path)
    return any(program.is_relative_to(root) for root in (portable_home(), Path(sys.prefix)))


def memory_in_use() -> int:
    """Bytes in use on the busiest graphics card; cheap enough to ask every few seconds."""
    if os.name != "nt":
        return 0
    try:
        totals = _counter_values(r"\GPU Adapter Memory(*)\Dedicated Usage")
    except (OSError, AttributeError) as exc:
        logger.debug("GPU counters are not available: %s", exc)
        return 0
    return max(totals.values(), default=0)


def video_memory() -> tuple[int, list[Usage]]:
    """Bytes in use on the busiest graphics card, and the other programs using them."""
    if os.name != "nt":
        return 0, []
    try:
        values = _counter_values(r"\GPU Process Memory(*)\Local Usage")
        totals = _counter_values(r"\GPU Adapter Memory(*)\Dedicated Usage")
    except (OSError, AttributeError) as exc:
        logger.debug("GPU counters are not available: %s", exc)
        return 0, []
    cards: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for name, used in values.items():
        if match := _INSTANCE.match(name):
            cards[match[2]][int(match[1])] += used
    in_use: dict[str, int] = defaultdict(int)
    for name, used in totals.items():
        if match := _CARD.search(name):
            in_use[match[0]] += used
    if not cards or not in_use:
        return 0, []
    card = max(in_use, key=lambda name: in_use[name])
    busiest = cards.get(card, {})
    others: dict[str, int] = defaultdict(int)
    for pid, used in busiest.items():
        path = _program_path(pid) if used >= NOTICEABLE // 8 else ""
        name = PureWindowsPath(path).name
        if path and name.casefold() not in SYSTEM_PROGRAMS and not _is_ours(path):
            others[name] += used
    ranked = sorted((Usage(*item) for item in others.items()), key=lambda item: -item.bytes)
    return in_use[card], ranked


def busy_values(total_gb: float | None) -> dict[str, str] | None:
    """Values for ``VRAM_BUSY`` when another program leaves too little video memory."""
    if not total_gb:
        return None
    in_use, others = video_memory()
    free = max(0.0, total_gb - in_use / GIB)
    if free >= min(COMFORTABLE_FREE_GB, total_gb * 0.75):
        return None
    if not others or others[0].bytes < NOTICEABLE:
        return None
    return {
        "program": others[0].program,
        "used": f"{others[0].bytes / GIB:.1f}",
        "free": f"{free:.1f}",
    }
