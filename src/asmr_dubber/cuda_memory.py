"""Hand video memory back once a model is no longer needed."""

from __future__ import annotations

import gc
import os

_MEM_COMMIT_RESERVE = 0x3000
_MEM_RELEASE = 0x8000
_PAGE_READWRITE = 0x04


def can_allocate(gigabytes: float) -> bool:
    """Whether Windows would still grant this much memory, without using any of it.

    Loading a model past the limit can end the whole program without an error message, so
    ask first.  A real request is made and returned at once, because the free-memory figure
    does not count a page file that Windows would enlarge on demand.
    """
    if os.name != "nt":
        return True
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.VirtualAlloc.restype = ctypes.c_void_p
    kernel32.VirtualAlloc.argtypes = [
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.c_ulong,
        ctypes.c_ulong,
    ]
    kernel32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong]
    address = kernel32.VirtualAlloc(
        None, int(gigabytes * 1024**3), _MEM_COMMIT_RESERVE, _PAGE_READWRITE
    )
    if not address:
        return False
    kernel32.VirtualFree(address, 0, _MEM_RELEASE)
    return True


def release_cuda_memory() -> None:
    """Free everything the finished model held on the GPU.

    ``empty_cache`` alone is not enough: cuBLAS keeps a few megabytes of workspace inside
    the block that held the weights, and that pins the whole block.  For the 1.7B check
    model it is 3.2 GB, which Windows also counts against system memory, so the dubbing
    model could fail to start again afterwards.
    """
    gc.collect()
    try:
        import torch
    except ImportError:
        return
    if not torch.cuda.is_available():
        return
    torch.cuda.synchronize()
    clear_workspaces = getattr(getattr(torch, "_C", None), "_cuda_clearCublasWorkspaces", None)
    if clear_workspaces is not None:
        clear_workspaces()
    torch.cuda.empty_cache()
