"""Full dubs: say less when a dubbed line is too long, instead of only speaking faster.

Dubbing first shows how long every line really is.  The lines that would still have to be
sped up noticeably get a shorter translation and one more take.
"""

from __future__ import annotations

import logging
from pathlib import Path
from statistics import median

from .audio import sentence_events
from .errors import AsmrDubberError, OperationCancelledError
from .model_registry import TTS_BACKENDS
from .models import DubProject, Sentence
from .task_control import CancellationSignal
from .translation_checks import _used_length
from .translation_revise_core import LLM_REVISION_PROVIDERS

logger = logging.getLogger(__name__)

# Up to here a faster line still sounds natural.
COMFORTABLE_SPEED = 1.1
# There is nothing left to cut from a line this short.
_SHORTEST_LINE = {"max_chars": 5, "max_words": 4}


def shortens_long_lines(project: DubProject) -> bool:
    settings = project.settings
    return (
        settings.replacement_shorten_long_lines
        and settings.separation_enabled
        and settings.separation_mix_mode == "replace"
        # Online voices are paid per line, so they are not asked twice.
        and TTS_BACKENDS[settings.tts_backend].runtime == "command"
        and settings.translation_provider in LLM_REVISION_PROVIDERS
        and project.source_language != settings.tts_target_language
    )


def long_lines(project: DubProject, project_dir: Path) -> tuple[list[Sentence], float]:
    """Lines whose dub does not fit, and how much text this voice says per second."""

    settings = project.settings
    budget_key = "max_words" if settings.tts_target_language == "en" else "max_chars"
    events = sentence_events(
        project_dir,
        project.sentences,
        settings.replacement_dubbing_offset_ms,
        settings.replacement_max_auto_speed,
        settings.replacement_timing_mode,
        trim_silence=True,
        source_duration_seconds=project.source.duration_seconds,
    )
    by_id = {sentence.id: sentence for sentence in project.sentences}
    rates = []
    too_long = []
    for event in events:
        sentence = by_id[event.sentence_id]
        used = _used_length(sentence.zh_text, budget_key)
        spoken = (event.effective_duration_seconds or 0.0) * event.speed_factor
        if spoken > 0.3 and used >= 3:
            rates.append(used / spoken)
        if (
            (event.speed_factor > COMFORTABLE_SPEED or event.remaining_overlap_seconds > 0.1)
            and used > _SHORTEST_LINE[budget_key]
            and not sentence.review_locked
        ):
            too_long.append(sentence)
    return too_long, median(rates) if rates else 0.0


def shorten_long_lines(
    project: DubProject,
    project_dir: Path,
    fresh: set[str],
    *,
    progress=None,
    cancel_event: CancellationSignal | None = None,
) -> list[str]:
    """Shorten those ``fresh`` translations that do not fit; returns the lines to redo.

    Without a key or a connection the finished dub stays as it is.
    """

    from .pipeline import _translate_project_impl

    lines, rate = long_lines(project, project_dir)
    lines = [sentence for sentence in lines if sentence.id in fresh]
    if not lines or not rate:
        return []
    before = {sentence.id: sentence.zh_text for sentence in lines}
    if progress:
        progress(f"{len(lines)} 句配音偏长，正在缩短译文", 0, len(lines))
    try:
        _translate_project_impl(
            project,
            project_dir,
            progress=progress,
            cancel_event=cancel_event,
            sentence_ids=list(before),
            compress=True,
            spoken_rate=rate,
        )
    except OperationCancelledError:
        raise
    except AsmrDubberError as exc:
        logger.warning("没能缩短偏长的译文，保留现有配音：%s", exc)
    changed = [sentence.id for sentence in lines if sentence.zh_text != before[sentence.id]]
    logger.info("配音偏长 %d 句，已缩短译文 %d 句", len(lines), len(changed))
    return changed
