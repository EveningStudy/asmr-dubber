"""Keep Windows awake while a task runs, so an overnight batch is not cut off by sleep."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


@contextmanager
def keep_awake() -> Iterator[None]:
    """Block automatic sleep for the calling thread; the screen may still turn off."""
    if os.name != "nt":
        yield
        return
    import ctypes

    request = ctypes.windll.kernel32.SetThreadExecutionState
    request.argtypes = [ctypes.c_uint]
    request(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    try:
        yield
    finally:
        request(ES_CONTINUOUS)
