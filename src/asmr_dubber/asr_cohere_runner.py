from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import time
import uuid
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from .constants import ASMR_VAD_MODEL
from .errors import AsmrDubberError
from .languages import SpeechSourceLanguage
from .models import ProjectSettings, Sentence
from .segmentation import TimedToken, restore_punctuation
from .task_control import CancellationSignal, check_cancelled

Progress = Callable[[str, int, int], None]

_COHERE_VAD_GAP_SECONDS = 0.45
_COHERE_SPLIT_SEARCH_FROM = 0.5
_COHERE_LANGUAGES = {"ja": "ja", "en": "en", "zh": "zh"}


def _can_use_asmr_vad() -> bool:
    from .environment import cached_model_path

    return (
        importlib.util.find_spec("onnxruntime") is not None
        and cached_model_path(ASMR_VAD_MODEL) is not None
    )


def _group_vad_segments(
    segments: list[Any], sample_rate: int, max_seconds: float
) -> list[tuple[int, int]]:
    groups: list[list[int]] = []
    gap = round(_COHERE_VAD_GAP_SECONDS * sample_rate)
    limit = round(max_seconds * sample_rate)
    for segment in segments:
        start, end = int(segment.start_sample), int(segment.end_sample)
        if groups and start - groups[-1][1] <= gap and end - groups[-1][0] <= limit:
            groups[-1][1] = max(groups[-1][1], end)
        else:
            groups.append([start, end])
    return [(start, end) for start, end in groups if end > start]


def _split_long_segment(
    clip: np.ndarray, sample_rate: int, max_seconds: float
) -> list[tuple[int, int]]:
    limit = round(max_seconds * sample_rate)
    frame = max(1, sample_rate // 10)
    cuts = [0]
    while len(clip) - cuts[-1] > limit:
        lo = cuts[-1] + round(limit * _COHERE_SPLIT_SEARCH_FROM)
        hi = cuts[-1] + limit
        frames = (hi - lo) // frame
        if frames < 1:
            cuts.append(hi)
            continue
        energy = np.square(clip[lo : lo + frames * frame].astype(np.float64)).reshape(frames, frame)
        cuts.append(lo + int(np.argmin(energy.mean(axis=1))) * frame + frame // 2)
    cuts.append(len(clip))
    return [(a, b) for a, b in pairwise(cuts) if b > a]


def _prepare_clips(
    analysis_audio: Path,
    settings: ProjectSettings,
    source_language: SpeechSourceLanguage,
    progress: Progress | None,
    cancel_event: CancellationSignal | None,
) -> tuple[int, list[tuple[int, int]], list[np.ndarray], bool]:
    from . import asr
    from .vad import detect_asmr_speech

    max_seconds = float(settings.asr_cohere_chunk_seconds)
    use_vad = source_language == "ja" and _can_use_asmr_vad()
    if use_vad:
        cancel_kwargs = {"cancel_event": cancel_event} if cancel_event is not None else {}
        segments = detect_asmr_speech(
            analysis_audio,
            threshold=settings.asr_asmr_vad_threshold,
            min_speech_ms=settings.asr_asmr_vad_min_speech_ms,
            min_silence_ms=settings.asr_asmr_vad_min_silence_ms,
            speech_pad_ms=settings.asr_asmr_vad_speech_pad_ms,
            progress=progress,
            **cancel_kwargs,
        )
        sample_rate = sf.info(analysis_audio).samplerate
        groups = _group_vad_segments(segments, sample_rate, max_seconds)
        if not groups:
            if asr._REVIEW_MODELS.get() is not None:
                return sample_rate, [], [], True
            raise AsmrDubberError("日语 ASMR 专用 VAD 没有检测到语音；请降低 VAD 阈值后重试。")
        pieces: list[tuple[int, int]] = []
        clips: list[np.ndarray] = []
        with sf.SoundFile(analysis_audio) as audio:
            for start, end in groups:
                audio.seek(start)
                clip = audio.read(end - start, dtype="float32", always_2d=True).mean(axis=1)
                for a, b in _split_long_segment(clip, sample_rate, max_seconds):
                    pieces.append((start + a, start + b))
                    clips.append(clip[a:b])
        return sample_rate, pieces, clips, True

    chunk_seconds = max_seconds if source_language == "ja" else min(30.0, max(max_seconds, 25.0))
    sample_rate, ranges = asr._audio_file_chunk_ranges(analysis_audio, chunk_seconds)
    return sample_rate, ranges, [], False


def _transcribe_cohere(
    analysis_audio: Path,
    settings: ProjectSettings,
    progress: Progress | None,
    cancel_event: CancellationSignal | None = None,
    *,
    source_language: SpeechSourceLanguage = "ja",
) -> tuple[list[Sentence], str]:
    from . import asr, cohere_transcribe
    from .asr_candidates import _preserve_nonverbal_vad_groups

    language = _COHERE_LANGUAGES.get(source_language)
    if language is None:
        raise AsmrDubberError(f"Cohere Transcribe 2.0 暂不支持该源语言：{source_language}")
    if not cohere_transcribe.runtime_python().is_file():
        raise AsmrDubberError("请先在模型页安装 Cohere Transcribe 2.0。")
    valid_models = {cohere_transcribe.MODEL_ID, str(cohere_transcribe.model_directory()), ""}
    if settings.asr_model not in valid_models:
        raise AsmrDubberError("Cohere Transcribe 2.0 只支持经过校验的内置固定快照。")
    if not cohere_transcribe.complete_model(verify=True):
        raise AsmrDubberError("Cohere Transcribe 2.0 模型缺失或校验失败；请在模型页重新下载。")
    check_cancelled(cancel_event)

    sample_rate, groups, vad_clips, used_vad = _prepare_clips(
        analysis_audio, settings, source_language, progress, cancel_event
    )
    if not groups:
        return [], source_language

    run_directory = asr.portable_home() / "temp" / "asr" / f"cohere-{uuid.uuid4().hex}"
    run_directory.mkdir(parents=True)
    request_file = run_directory / "request.json"
    output_file = run_directory / "result.json"
    log_file = run_directory / "worker.log"
    request_file.write_text(
        json.dumps(
            {
                "audio": str(analysis_audio.resolve()),
                "model": str(cohere_transcribe.model_directory()),
                "sample_rate": sample_rate,
                "clips": [
                    {"start": start, "end": end, "level_whisper": True} for start, end in groups
                ],
                "language": language,
                "settings": settings.model_dump(),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    process = None
    try:
        with log_file.open("w", encoding="utf-8") as output:
            process = asr.subprocess.Popen(
                [
                    str(cohere_transcribe.runtime_python()),
                    str(Path(__file__).with_name("cohere_worker.py")),
                    "--request",
                    str(request_file),
                    "--output",
                    str(output_file),
                ],
                cwd=cohere_transcribe.runtime_root(),
                env=asr.isolated_runtime_environment("cohere-transcribe-2"),
                stdout=output,
                stderr=asr.subprocess.STDOUT,
                creationflags=asr.subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                start_new_session=os.name != "nt",
            )
            asr.register_process(process, cancel_event)
            deadline = time.monotonic() + settings.asr_cohere_timeout_seconds
            current_clip = 0
            started_at = time.monotonic()
            last_heartbeat = started_at
            last_message = f"Cohere Transcribe 2.0 初始化中（共 {len(groups)} 段）"
            with log_file.open(encoding="utf-8", errors="replace") as reader:
                while process.poll() is None:
                    check_cancelled(cancel_event)
                    if time.monotonic() > deadline:
                        raise AsmrDubberError(
                            "Cohere Transcribe 2.0 推理超时；请缩短分段或增加超时时间。"
                        )
                    saw_progress = False
                    for line in reader:
                        try:
                            message = json.loads(line).get("progress")
                        except (json.JSONDecodeError, AttributeError):
                            continue
                        if message:
                            saw_progress = True
                            last_message = str(message)
                            match = re.search(
                                r"Cohere Transcribe 2\.0\s+识别分块\s+(\d+)", last_message
                            )
                            if match:
                                current_clip = max(
                                    current_clip,
                                    min(len(groups), int(match.group(1))),
                                )
                            if progress:
                                progress(last_message, current_clip, len(groups))
                    now = time.monotonic()
                    if saw_progress:
                        last_heartbeat = now
                    elif progress and now - last_heartbeat >= 2.0:
                        progress(
                            f"{last_message} · 仍在处理，已运行 {now - started_at:.0f} 秒",
                            current_clip,
                            len(groups),
                        )
                        last_heartbeat = now
                    time.sleep(0.1)
        check_cancelled(cancel_event)
        if process.returncode or not output_file.is_file():
            detail = log_file.read_text(encoding="utf-8", errors="replace")[-4000:]
            raise AsmrDubberError(
                f"Cohere Transcribe 2.0 识别失败（退出码 {process.returncode}）：{detail}"
            )
        payload = json.loads(output_file.read_text(encoding="utf-8"))
        tokens: list[TimedToken] = []
        texts: list[str] = []
        clip_texts: list[str] = []
        for row in payload["clips"]:
            text = str(row.get("text") or "").strip()
            clip_texts.append(text)
            if not text:
                continue
            texts.append(text)
            clip_start_s = int(row["start"]) / sample_rate
            clip_end_s = int(row["end"]) / sample_rate
            clip_tokens: list[TimedToken] = []
            for item in row.get("tokens") or []:
                token = asr._offset_finite_token(
                    item.get("text"),
                    item.get("start"),
                    item.get("end"),
                    clip_start_s,
                )
                if token is not None:
                    clip_tokens.append(
                        TimedToken(
                            text=token.text,
                            start_seconds=token.start_seconds,
                            end_seconds=min(clip_end_s, token.end_seconds),
                        )
                    )
            if not clip_tokens:
                fallback = asr._finite_token(text, clip_start_s, clip_end_s)
                if fallback is not None:
                    clip_tokens.append(fallback)
            tokens.extend(restore_punctuation(clip_tokens, text))
        joiner = " " if source_language == "en" else ""
        finished, detected_language = asr._finish_tokens(
            tokens,
            joiner.join(texts),
            source_language,
            settings,
            source_language,
            restore=False,
        )
        if used_vad and vad_clips:
            finished = _preserve_nonverbal_vad_groups(
                finished, clip_texts, groups, vad_clips, sample_rate
            )
        return finished, detected_language
    finally:
        if process is not None:
            asr.terminate_process_tree(process)
            asr.unregister_process(process, cancel_event)
        shutil.rmtree(run_directory, ignore_errors=True)
