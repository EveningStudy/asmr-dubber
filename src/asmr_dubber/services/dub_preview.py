"""Where every finished dub plays, how loud it is and what it looks like, for the page."""

import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import pipeline, pipeline_subtitles
from ..audio import active_rms_dbfs, extract_waveform_peaks


@lru_cache(maxsize=512)
def _peaks(path: Path, _modified: int, start: float, end: float, bins: int, absolute: bool):
    return extract_waveform_peaks(path, start, end, bins=bins, normalize=not absolute)


def peaks(path: Path, start: float, end: float, bins: int, *, absolute=False) -> list[float]:
    return _peaks(path, path.stat().st_mtime_ns, start, end, bins, absolute)


@lru_cache(maxsize=2048)
def _voice_level(path: Path, _modified: int, start: float, end: float) -> float | None:
    """The level of the audible part of a range, the way the mixer measures it."""

    try:
        with sf.SoundFile(path) as handle:
            rate = handle.samplerate
            handle.seek(min(handle.frames, round(start * rate)))
            data = handle.read(max(1, round((end - start) * rate)), "float64", always_2d=True)
    except (OSError, RuntimeError):
        return None
    if not data.size:
        return None
    level = active_rms_dbfs(np.sqrt(np.mean(data**2, axis=1)).astype(np.float32), rate)
    return level if math.isfinite(level) else None


def _gain_db(settings, sentence, source: Path, clip: Path, span: tuple[float, float]) -> float:
    """The gain the mixer will give this line, without its peak protection."""

    prefix = "replacement_" if settings.separation_mix_mode == "replace" else ""

    def value(name):
        return getattr(settings, prefix + name)

    gain = float(value("chinese_gain_db")) + sentence.chinese_audio_gain_db
    if not value("normalize_chinese_loudness"):
        return gain
    level = _voice_level(clip, clip.stat().st_mtime_ns, *span)
    if level is None:
        return gain
    target = value("chinese_target_active_rms_dbfs")
    if value("match_source_loudness"):
        floor = value("chinese_min_active_rms_dbfs")
        original = _voice_level(
            source, source.stat().st_mtime_ns, sentence.start_seconds, sentence.end_seconds
        )
        wanted = floor if original is None else original + value("chinese_relative_loudness_db")
        target = min(target, max(floor, wanted))
    return gain + min(target - level, value("chinese_max_loudness_boost_db"))


def timeline(project, directory: Path, source: Path, start: float, end: float) -> dict:
    """Every dub after fitting; those inside the range also carry their sound."""

    offset_ms, timings = pipeline_subtitles.dubbing_timeline(project, directory)
    root = directory.resolve()
    # A full dub plays without the silence around the voice.
    trimmed = project.settings.separation_enabled and (
        project.settings.separation_mix_mode == "replace"
    )
    dubs = []
    for sentence in project.sentences:
        timing = timings.get(sentence.id)
        if timing is None:
            continue
        duration = timing.effective_duration_seconds
        dub = {
            "id": sentence.id,
            "start": timing.start_seconds,
            "duration": duration,
            "speed": timing.speed_factor,
            "delay": max(
                0.0, timing.start_seconds - pipeline.dubbing_start_seconds(sentence, offset_ms)
            ),
            "overlap": timing.remaining_overlap_seconds,
        }
        if timing.start_seconds < end and timing.start_seconds + duration > start:
            clip = (root / sentence.tts_file).resolve() if sentence.tts_file else None
            if clip is not None and clip.is_relative_to(root) and clip.is_file():
                begin = pipeline.speech_bounds(clip)[0] if trimmed else 0.0
                span = (begin, begin + timing.original_duration_seconds)
                dub["skip"] = begin
                dub["peaks"] = peaks(clip, *span, 96)
                dub["gain"] = round(_gain_db(project.settings, sentence, source, clip, span), 2)
        dubs.append(dub)
    return {"offset": offset_ms / 1000, "dubs": dubs}
