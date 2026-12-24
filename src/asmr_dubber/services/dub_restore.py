"""Give sentences back the dub they had before an edit was undone."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..models import DubProject
from ..tts import tts_cache_key
from .project_records import project_asset


def restore_dubs(project: DubProject, directory: Path, dubs: Iterable[dict[str, Any]]) -> int:
    """Reattach dubs named by the page; the cache key proves that each still fits its line."""

    lines = {sentence.id: sentence for sentence in project.sentences}
    restored = 0
    for dub in dubs:
        sentence = lines.get(str(dub.get("id")))
        if sentence is None or sentence.tts_file or not sentence.target_text:
            continue
        if project_asset(directory, dub.get("tts_file")) is None:
            continue
        attempt = sentence.tts_attempt
        sentence.tts_attempt = int(dub.get("tts_attempt") or 0)
        key = tts_cache_key(project, sentence)
        if key != dub.get("tts_cache_key"):
            sentence.tts_attempt = attempt
            continue
        sentence.tts_file = dub["tts_file"]
        sentence.tts_cache_key = key
        sentence.tts_duration_seconds = dub.get("tts_duration_seconds")
        sentence.tts_warning = dub.get("tts_warning")
        sentence.tts_candidates = [
            {name: take.get(name) for name in ("attempt", "file", "duration", "warning")}
            for take in dub.get("tts_candidates") or []
            if project_asset(directory, take.get("file"))
        ]
        sentence.status = "synthesized"
        restored += 1
    return restored
