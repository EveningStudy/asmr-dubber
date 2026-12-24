"""Ask the operating system for a folder or media file; filesystem work stays in services."""

import os
from pathlib import Path

from ..audio import probe_audio
from ..errors import ProjectError
from ..platforms import open_directory

_MEDIA = (
    "*.wav;*.flac;*.mp3;*.m4a;*.aac;*.ogg;*.opus;*.wma;*.mp4;*.mkv;*.mov;*.webm;*.avi;*.ts;*.m2ts"
)


def folder():
    if os.name != "nt":
        return {"path": ""}
    from ..native_dialog import choose

    return {"path": choose(folder=True)}


def media_file():
    if os.name != "nt":
        return {"path": "", "name": "", "native": False}
    from ..native_dialog import choose

    chosen = choose(filters=(("Audio & Video", _MEDIA), ("*.*", "*.*")))
    return {
        "path": chosen,
        "name": Path(chosen).name if chosen else "",
        "duration": _duration(chosen),
        "native": True,
    }


def _duration(path):
    """Length for display only; creating the work reports files that cannot be read."""
    if not path:
        return None
    try:
        return probe_audio(path, sha256="0" * 64).duration_seconds
    except ProjectError:
        return None


def open_output(path):
    directory = Path(path).resolve()
    if not directory.is_dir():
        raise ValueError("输出文件夹不存在。")
    return {"path": str(open_directory(directory))}


def reference_upload(path):
    from .media import discard_upload
    from .settings import reference_upload as store

    stored = store(path)
    discard_upload(path)
    return {"path": stored}
