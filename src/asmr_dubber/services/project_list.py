"""What the works page shows about every project, without opening them one by one."""

import json
import logging
from functools import lru_cache
from pathlib import Path

from .. import pipeline
from ..models import load_project
from . import project_records, project_review

logger = logging.getLogger(__name__)

# Lines that never get a translation or a dub: sound effects, fillers, recognition noise.
SILENT = frozenset({"skipped_sound", "skipped_filler", "skipped_hallucination", "skipped_tts"})


def spoken_lines(project):
    return [s for s in project.sentences if s.enabled and s.status not in SILENT]


def undubbed(project):
    return [
        s
        for s in spoken_lines(project)
        if s.target_text and s.chinese_audio_enabled and not s.tts_file
    ]


def content(settings):
    """The product this project makes, named like the batch products."""
    if not settings.export_audio:
        return "subtitles"
    return "replacement" if settings.separation_mix_mode == "replace" else "dubbing"


def _origin(directory):
    try:
        origin = json.loads((directory / "batch-origin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return origin if isinstance(origin, dict) else {}


@lru_cache(maxsize=512)
def _summary(manifest, _stamps):
    active, directory = load_project(manifest)
    lines = spoken_lines(active)
    residual = project_review.replacement_flags(active, directory)
    origin = _origin(directory)
    return {
        "title": str(origin.get("track") or "") or pipeline._PROJECT_STAMP.sub("", directory.name),
        "work": str(origin.get("work") or ""),
        "plan": str(origin.get("plan_id") or ""),
        "content": content(active.settings),
        "source_language": active.source_language,
        "duration": active.source.duration_seconds,
        "sentences": len(active.sentences),
        "lines": len(lines),
        "translated": sum(bool(s.target_text) for s in lines),
        "synthesized": sum(bool(s.tts_file) for s in lines),
        "undubbed": len(undubbed(active)),
        "problems": sum(
            bool(
                s.translation_warning
                or s.error
                or (s.tts_file and s.tts_warning)
                or s.id in residual
            )
            for s in lines
        ),
        "exported": bool(
            active.output_file or active.chinese_stem_file or active.subtitle_srt_file
        ),
        "updated_at": str(active.updated_at),
    }


def _stamp(path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def summaries(projects_root):
    result = []
    for label, manifest in project_records.recent_projects(projects_root):
        folder = Path(manifest).parent
        stamps = tuple(
            _stamp(folder / name)
            for name in ("project.json", project_review.REPORT, "batch-origin.json")
        )
        entry = {"label": label, "manifest": manifest}
        try:
            result.append({**entry, **_summary(manifest, stamps)})
        except Exception as exc:
            # One unreadable manifest must not hide every other project.
            logger.warning("Skipping unreadable project %s: %s", manifest, exc)
            result.append({**entry, "title": folder.name, "error": str(exc)})
    return result
