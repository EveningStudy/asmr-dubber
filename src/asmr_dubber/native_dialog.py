"""The Windows file and folder picker, opened directly instead of through PowerShell.

Starting PowerShell took about a second before the dialog appeared, and its folder
picker was the old tree without an address bar.
"""

import ctypes
import sys
import uuid
from ctypes import POINTER, byref, c_int, c_uint, c_ulong, c_void_p, c_wchar_p

_CLASS = uuid.UUID("dc1c5a9c-e88a-4dde-a5a1-60f82a20aef7")  # FileOpenDialog
_INTERFACE = uuid.UUID("d57c7288-d4ad-4768-be02-9d969532d960")  # IFileOpenDialog
_CANCELLED = -2147023673  # HRESULT_FROM_WIN32(ERROR_CANCELLED)
_PICK_FOLDERS, _FILE_SYSTEM, _MUST_EXIST = 0x20, 0x40, 0x1000
_FILE_PATH = 0x80058000  # SIGDN_FILESYSPATH
# Positions in the IFileDialog and IShellItem function tables.
_RELEASE, _SHOW, _SET_TYPES, _SET_OPTIONS, _GET_OPTIONS = 2, 3, 4, 9, 10
_SET_TITLE, _GET_RESULT, _DISPLAY_NAME = 17, 20, 5


class _Filter(ctypes.Structure):
    _fields_ = [("name", c_wchar_p), ("pattern", c_wchar_p)]


def _call(instance, position, *arguments):
    """Call one COM method; the types come from the arguments themselves."""
    assert sys.platform == "win32"
    table = ctypes.cast(instance, POINTER(POINTER(c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *(type(a) for a in arguments))
    return prototype(table[position])(instance, *arguments)


def _pointer(value):
    return ctypes.cast(byref(value), c_void_p)


def choose(*, folder=False, title="ASMR Dubber", filters=()):
    """Return the chosen path, or an empty string when the user cancels."""
    assert sys.platform == "win32"
    ole = ctypes.OleDLL("ole32")
    user = ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = c_void_p
    ole.CoInitializeEx(None, 2)
    dialog, item, path = c_void_p(), c_void_p(), c_wchar_p()
    try:
        ole.CoCreateInstance(
            _CLASS.bytes_le, None, 1, _INTERFACE.bytes_le, ctypes.cast(byref(dialog), c_void_p)
        )
        options = c_uint()
        _call(dialog, _GET_OPTIONS, _pointer(options))
        wanted = options.value | _FILE_SYSTEM | _MUST_EXIST | (_PICK_FOLDERS if folder else 0)
        _call(dialog, _SET_OPTIONS, c_uint(wanted))
        _call(dialog, _SET_TITLE, c_wchar_p(title))
        if filters:
            rows = (_Filter * len(filters))(*filters)
            _call(dialog, _SET_TYPES, c_uint(len(filters)), ctypes.cast(rows, c_void_p))
        try:
            _call(dialog, _SHOW, c_void_p(user.GetForegroundWindow()))
        except OSError as exc:
            if exc.winerror == _CANCELLED:
                return ""
            raise
        _call(dialog, _GET_RESULT, _pointer(item))
        _call(item, _DISPLAY_NAME, c_int(ctypes.c_int32(_FILE_PATH).value), _pointer(path))
        return path.value or ""
    finally:
        if path:
            ole.CoTaskMemFree.argtypes = [c_void_p]
            ole.CoTaskMemFree.restype = None
            ole.CoTaskMemFree(path)
        release = ctypes.WINFUNCTYPE(c_ulong, c_void_p)
        for instance in (item, dialog):
            if instance:
                table = ctypes.cast(instance, POINTER(POINTER(c_void_p))).contents
                release(table[_RELEASE])(instance)
        ctypes.WinDLL("ole32").CoUninitialize()
