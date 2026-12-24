from __future__ import annotations

import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from .constants import (
    DEFAULT_ALIGNER_MODEL,
    DEFAULT_ASR_REVIEW_MODELS,
    DEFAULT_ASR_REVIEW_PROMPT,
    DEFAULT_ASR_REVIEW_TEXT_PRIORITY,
    DEFAULT_ASR_REVIEW_TIMESTAMP_PRIORITY,
    DEFAULT_CHINESE_DUBBING_OFFSET_MS,
    DEFAULT_CHINESE_MAX_AUTO_SPEED,
    DEFAULT_CHINESE_RELATIVE_LOUDNESS_DB,
    DEFAULT_INDEXTTS25_CONFIG,
    DEFAULT_INDEXTTS25_MODEL_DIR,
    DEFAULT_INDEXTTS_CONFIG,
    DEFAULT_INDEXTTS_EMOTION_WEIGHT,
    DEFAULT_INDEXTTS_MODEL_DIR,
    DEFAULT_TRANSLATION_MODEL,
    MAX_CHINESE_AUTO_SPEED,
    PROJECT_SCHEMA_VERSION,
    RECOMMENDED_ASR_BACKEND,
    RECOMMENDED_ASR_MODEL,
    RECOMMENDED_TTS_BACKEND,
    RECOMMENDED_TTS_MODEL,
)
from .errors import ProjectConflictError, ProjectError
from .languages import SourceLanguage
from .moss import DEFAULT_PROMPT as MOSS_DEFAULT_PROMPT
from .project_migration import (
    adapt_settings_values_for_source_language,
    default_sentence_error_code,
    is_legacy_asr_review_prompt,
    migrate_project_payload,
    normalize_project_settings_dict,
    validate_moss_generation_json,
    validate_separation_json_object,
)
from .settings_groups import (
    AsrSettingsGroup,
    MixSettingsGroup,
    MixVariantSettings,
    SeparationSettingsGroup,
    SubtitleSettingsGroup,
    TranslationSettingsGroup,
    TtsSettingsGroup,
    build_asr_group,
    build_mix_group,
    build_separation_group,
    build_subtitles_group,
    build_translation_group,
    build_tts_group,
)
from .storage import atomic_write_text, exclusive_file_lock

_is_legacy_asr_review_prompt = is_legacy_asr_review_prompt


class SentenceStatus(StrEnum):
    """Lifecycle state of a single dubbing sentence (W8 / H3)."""

    PENDING = "pending"
    REVIEW_ACCEPTED = "review_accepted"
    TRANSLATED = "translated"
    TRANSLATION_FAILED = "translation_failed"
    SYNTHESIZED = "synthesized"
    SKIPPED_FILLER = "skipped_filler"
    SKIPPED_HALLUCINATION = "skipped_hallucination"
    SKIPPED_SOUND = "skipped_sound"
    SKIPPED_TTS = "skipped_tts"
    ERROR = "error"


SentenceStatusValue = (
    SentenceStatus
    | Literal[
        "pending",
        "review_accepted",
        "translated",
        "translation_failed",
        "synthesized",
        "skipped_filler",
        "skipped_hallucination",
        "skipped_sound",
        "skipped_tts",
        "error",
    ]
)


class AudioInfo(BaseModel):
    path: str
    sha256: str
    duration_seconds: float = Field(gt=0)
    sample_rate: int = Field(gt=0)
    channels: int = Field(gt=0)
    channel_layout: str | None = None
    codec: str | None = None
    media_type: Literal["audio", "video"] = "audio"
    video_codec: str | None = None
    video_width: int | None = Field(default=None, gt=0)
    video_height: int | None = Field(default=None, gt=0)
    video_frame_rate: float | None = Field(default=None, gt=0)


class Sentence(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    speaker_id: str | None = None
    source_text: str = Field(validation_alias=AliasChoices("source_text", "ja_text"))
    target_text: str = Field(
        default="",
        validation_alias=AliasChoices("target_text", "zh_text"),
    )
    enabled: bool = True
    reference_file: str | None = None
    tts_file: str | None = None
    tts_duration_seconds: float | None = None
    tts_cache_key: str | None = None
    status: SentenceStatusValue = SentenceStatus.PENDING
    error_code: str | None = None
    error: str | None = None
    script_review_note: str | None = None
    review_locked: bool = False
    original_audio_enabled: bool | None = None
    original_audio_gain_db: float = Field(default=0, ge=-60, le=12)
    chinese_audio_enabled: bool = True
    chinese_audio_gain_db: float = Field(default=0, ge=-60, le=12)
    # Times the dub was regenerated because the automatic check rejected it.
    tts_attempt: int = Field(default=0, ge=0, le=100_000)
    # Set when the dub still failed the automatic check after the retries.
    tts_warning: str | None = None
    # Set when the automatic check after translation found a likely problem (D5).
    translation_warning: str | None = None
    # Alternative takes of this line (F1): {attempt, file, duration, warning}.
    tts_candidates: list[dict[str, Any]] = Field(default_factory=list)
    voice_mode: Literal["modal", "whisper"] | None = None

    @field_validator("source_text", "target_text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("status", mode="before")
    @classmethod
    def coerce_status(cls, value: Any) -> SentenceStatus:
        return value if isinstance(value, SentenceStatus) else SentenceStatus(str(value))

    @property
    def ja_text(self) -> str:
        """Compatibility alias for callers and projects created before schema v3."""

        return self.source_text

    @ja_text.setter
    def ja_text(self, value: str) -> None:
        self.source_text = value.strip()

    @property
    def zh_text(self) -> str:
        """Compatibility alias for callers and projects created before schema v4."""

        return self.target_text

    @zh_text.setter
    def zh_text(self, value: str) -> None:
        self.target_text = value.strip()

    def set_error(self, message: str, code: str | None = None) -> None:
        self.error = message
        self.error_code = code or default_sentence_error_code(str(self.status))

    def clear_error(self) -> None:
        self.error = None
        self.error_code = None

    def model_copy(
        self,
        *,
        update: Mapping[str, Any] | None = None,
        deep: bool = False,
    ) -> Sentence:
        if update:
            remapped = dict(update)
            if "zh_text" in remapped and "target_text" not in remapped:
                remapped["target_text"] = str(remapped.pop("zh_text") or "").strip()
            else:
                remapped.pop("zh_text", None)
            if "ja_text" in remapped and "source_text" not in remapped:
                remapped["source_text"] = str(remapped.pop("ja_text") or "").strip()
            else:
                remapped.pop("ja_text", None)
            if "error" in remapped and not remapped["error"] and "error_code" not in remapped:
                remapped["error_code"] = None
            update = remapped
        return super().model_copy(update=dict(update) if update is not None else None, deep=deep)

    @model_validator(mode="after")
    def valid_range(self) -> Sentence:
        if self.end_seconds <= self.start_seconds:
            raise ValueError("sentence end must be after start")
        if self.error and not self.error_code:
            self.error_code = default_sentence_error_code(str(self.status))
        elif not self.error:
            self.error_code = None
        return self


class ProjectSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    def validate_mix_dependencies(self) -> None:
        if self.separation_mix_mode == "replace" and not self.separation_enabled:
            raise ProjectError("中文替换需要开启人声分离。请改回双语，或先开启人声分离后保存。")

    separation_enabled: bool = False
    separation_backend: Literal["local", "replicate", "http"] = "local"
    separation_model: str = "vocals_mel_band_roformer.ckpt"
    separation_device: Literal["cuda", "cpu"] = "cuda"
    separation_chunk_seconds: float = Field(default=30, ge=5, le=300)
    separation_overlap_seconds: float = Field(default=1, ge=0, le=3)
    separation_timeout_seconds: float = Field(default=1800, ge=30, le=14400)
    separation_use_autocast: bool = True
    separation_normalization: float = Field(default=1, gt=0, le=1)
    separation_vocal_stem: str = "Vocals"
    separation_common_params: str = (
        '{"invert_using_spec":false,"use_torch_compile":false,'
        '"use_native_fp16":false,"amplification_threshold":0.0}'
    )
    separation_mdx_params: str = (
        '{"hop_length":1024,"segment_size":256,"overlap":0.25,'
        '"batch_size":1,"enable_denoise":false}'
    )
    separation_vr_params: str = (
        '{"batch_size":1,"window_size":512,"aggression":5,'
        '"enable_tta":false,"enable_post_process":false,'
        '"post_process_threshold":0.2,"high_end_process":false}'
    )
    separation_demucs_params: str = (
        '{"segment_size":"Default","shifts":2,"overlap":0.25,"segments_enabled":true}'
    )
    separation_mdxc_params: str = (
        '{"segment_size":256,"override_model_segment_size":true,'
        '"batch_size":1,"overlap":4,"pitch_shift":0}'
    )
    separation_api_url: str = ""
    separation_api_model: str = ""
    separation_api_audio_field: str = "audio"
    separation_api_output_field: str = "vocals"
    separation_api_params: str = "{}"
    separation_cloud_consent: bool = False
    separation_mix_mode: Literal["bilingual", "replace"] = "bilingual"
    separation_keep_original: Literal["none", "unvoiced", "manual"] = "none"
    separation_keep_ids: str = ""
    separation_keep_padding_ms: float = Field(default=40, ge=0, le=500)
    spatial_rtf_enabled: bool = True
    spatial_rtf_strength: float = Field(default=1, ge=0, le=1)
    spatial_rtf_level_strength: float = Field(default=0.7, ge=0, le=1)
    spatial_rtf_color_strength: float = Field(default=0.35, ge=0, le=1)
    spatial_rtf_fft_size: Literal[0, 1024, 2048, 4096, 8192] = 0
    spatial_rtf_hop_divisor: Literal[4, 8, 16] = 8
    spatial_rtf_block_seconds: float = Field(default=10, ge=1, le=30)
    spatial_rtf_vocal_weighting: bool = True
    # 16 kHz references: full-band ones carried breath and mouth noise into IndexTTS
    # output as audible crackle in blind listening tests.
    reference_audio_mode: Literal["legacy", "fullband", "fullband_vocals"] = "legacy"

    @field_validator(
        "separation_mdx_params",
        "separation_vr_params",
        "separation_demucs_params",
        "separation_mdxc_params",
        "separation_api_params",
        "separation_common_params",
    )
    @classmethod
    def separation_json_object(cls, value: str, info: ValidationInfo) -> str:
        return validate_separation_json_object(value, info.field_name or "")

    asr_backend: Literal[
        "cohere_transcribe_2",
        "moss_transcribe_diarize",
        "generic_asr_api",
        "parakeet_nemo",
        "kotoba_whisper",
        "faster_whisper",
        "qwen3_asr",
        "anime_whisper",
    ] = RECOMMENDED_ASR_BACKEND
    asr_model: str = RECOMMENDED_ASR_MODEL
    asr_batch_size: int = Field(default=1, ge=1, le=32)
    asr_device: str = "cuda"
    asr_compute_type: str = "float16"
    asr_beam_size: int = Field(default=5, ge=1, le=100)
    asr_vad_filter: bool = False
    asr_vad_mode: Literal["off", "backend", "asmr"] = "off"
    asr_vad_min_silence_ms: int = Field(default=500, ge=50, le=10_000)
    asr_asmr_vad_threshold: float = Field(default=0.35, ge=0.05, le=0.95)
    asr_asmr_vad_min_speech_ms: int = Field(default=150, ge=20, le=10_000)
    asr_asmr_vad_min_silence_ms: int = Field(default=100, ge=20, le=10_000)
    asr_asmr_vad_speech_pad_ms: int = Field(default=200, ge=0, le=5_000)
    aligner_model: str = DEFAULT_ALIGNER_MODEL
    asr_forced_alignment_enabled: bool = False
    asr_diarize_speakers: bool = False
    asr_speaker_count: int = Field(default=0, ge=0, le=12)
    asr_condition_on_previous_text: bool = True
    asr_initial_prompt: str = ""
    asr_timeout_seconds: float = Field(default=600.0, ge=10.0, le=7200.0)
    asr_api_base_url: str = "http://127.0.0.1:8000/v1"
    asr_api_extra_body: str = "{}"
    asr_parakeet_decoder: Literal["tdt", "ctc"] = "tdt"
    asr_chunk_seconds: float = Field(default=120.0, ge=15.0, le=600.0)
    asr_kotoba_chunk_seconds: float = Field(default=30.0, ge=5.0, le=120.0)
    asr_moss_chunk_seconds: float = Field(default=300, ge=15, le=5400)
    asr_moss_dtype: Literal["auto", "bfloat16", "float16", "float32"] = "auto"
    asr_moss_attention: Literal["sdpa", "flash_attention_2", "eager"] = "sdpa"
    asr_moss_max_new_tokens: int = Field(default=16384, ge=128, le=65536)
    asr_moss_max_context: int = Field(default=131072, ge=1024, le=131072)
    asr_moss_do_sample: bool = False
    asr_moss_temperature: float = Field(default=1.0, gt=0, le=2)
    asr_moss_top_p: float = Field(default=1.0, gt=0, le=1)
    asr_moss_top_k: int = Field(default=50, ge=0, le=1000)
    asr_moss_num_beams: int = Field(default=1, ge=1, le=16)
    asr_moss_repetition_penalty: float = Field(default=1.0, ge=0.1, le=3)
    asr_moss_use_cache: bool = True
    asr_moss_seed: int = Field(default=0, ge=0, le=4294967295)
    asr_moss_prompt: str = MOSS_DEFAULT_PROMPT
    asr_moss_hotwords: str = ""
    asr_moss_generation_params: str = "{}"
    asr_moss_timeout_seconds: float = Field(default=7200, ge=30, le=86400)
    asr_cohere_transcript_mode: Literal["verbatim", "clean"] = "verbatim"
    asr_cohere_dtype: Literal["auto", "bfloat16", "float16", "float32"] = "auto"
    asr_cohere_chunk_seconds: float = Field(default=15.0, ge=5.0, le=35.0)
    asr_cohere_timeout_seconds: float = Field(default=3600.0, ge=30.0, le=86400.0)
    asr_review_enabled: bool = False
    asr_review_mode: Literal["suggest", "conservative"] = "suggest"
    asr_review_window_seconds: float = Field(default=30.0, ge=10.0, le=90.0)
    asr_review_context_seconds: float = Field(default=0.5, ge=0.0, le=3.0)
    asr_review_models: list[str] = Field(
        default_factory=lambda: list(DEFAULT_ASR_REVIEW_MODELS),
        max_length=6,
    )
    asr_review_text_priority_model: str = DEFAULT_ASR_REVIEW_TEXT_PRIORITY
    asr_review_timestamp_priority_model: str = DEFAULT_ASR_REVIEW_TIMESTAMP_PRIORITY
    asr_review_background: str = ""
    asr_review_prompt: str = DEFAULT_ASR_REVIEW_PROMPT
    asr_review_max_drift_seconds: float = Field(default=1.5, ge=0.1, le=10.0)
    pause_split_seconds: float = Field(default=0.55, ge=0.1, le=5.0)
    max_sentence_seconds: float = Field(default=15.0, ge=2.0, le=60.0)
    translation_provider: str = "deepseek"
    translation_model: str = DEFAULT_TRANSLATION_MODEL
    translation_base_url: str = ""
    translation_prompt: str = ""
    tts_target_language: Literal["zh", "en"] = "zh"
    translation_temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    translation_top_p: float = Field(default=1.0, gt=0.0, le=1.0)
    translation_max_output_tokens: int = Field(default=16_384, ge=1_024, le=131_072)
    translation_send_context: bool = True
    translation_context_sentences: int = Field(default=24, ge=0, le=200)
    translation_memory_sentences: int = Field(default=50, ge=0, le=500)
    translation_deepl_formality: str = "default"
    translation_microsoft_region: str = ""
    translation_extra_body: str = "{}"
    translation_sound_policy: Literal["skip", "romaji", "keep_source"] = "skip"
    tts_backend: Literal[
        "indextts2_5",
        "indextts2",
        "indextts2_api",
        "generic_tts_api",
        "gpt_sovits",
        "cosyvoice",
        "fish_speech",
        "edge_tts",
        "mimo_tts",
        "minimax",
    ] = RECOMMENDED_TTS_BACKEND
    tts_model: str = RECOMMENDED_TTS_MODEL
    tts_device: str = "cuda"
    tts_reference_source: Literal["project_sentence", "external"] = "project_sentence"
    tts_external_reference_audio: str = ""
    tts_external_reference_text: str = ""
    tts_external_reference_language: Literal["auto", "ja", "en", "zh"] = "auto"
    tts_api_base_url: str = "http://127.0.0.1:9880"
    tts_api_extra_body: str = "{}"
    tts_timeout_seconds: float = Field(default=600.0, ge=10.0, le=7200.0)
    tts_request_concurrency: int = Field(default=2, ge=1, le=8)
    tts_model_path: str = str(DEFAULT_INDEXTTS_MODEL_DIR)
    tts_config_path: str = str(DEFAULT_INDEXTTS_CONFIG)
    tts_executable: str = ""
    tts_speed: float = Field(default=1.0, ge=0.25, le=4.0)
    tts_voice: str = ""
    tts_volume: float = Field(default=1.0, ge=0.1, le=10.0)
    tts_pitch: int = Field(default=0, ge=-12, le=12)
    tts_emotion: str = "auto"
    tts_style_prompt: str = ""
    tts_temperature: float = Field(default=0.8, ge=0.0, le=2.0)
    tts_top_p: float = Field(default=0.9, gt=0.0, le=1.0)
    tts_index_use_fp16: bool = True
    tts_index_emo_alpha: float = Field(
        default=DEFAULT_INDEXTTS_EMOTION_WEIGHT,
        ge=0.0,
        le=1.0,
    )
    tts_index_speaker_source: Literal[
        "project_reference",
        "sentence_reference",
        "external",
    ] = "project_reference"
    tts_index_emotion_source: Literal[
        "sentence_reference",
        "project_reference",
        "speaker_reference",
        "external",
        "text",
        "vector",
    ] = "sentence_reference"
    tts_index_external_emotion_audio: str = ""
    tts_index_emo_text: str = ""
    tts_index25_model_path: str = str(DEFAULT_INDEXTTS25_MODEL_DIR)
    tts_index25_config_path: str = str(DEFAULT_INDEXTTS25_CONFIG)
    tts_index25_language: Literal["zh", "en", "ja", "es", "ar"] = "zh"
    tts_index25_use_bf16: bool = True
    tts_index25_use_cuda_kernel: bool = False
    tts_index25_use_deepspeed: bool = False
    tts_index25_use_accel: bool = False
    tts_index25_use_torch_compile: bool = False
    tts_index25_emotion_vector: list[Annotated[float, Field(ge=0.0, le=1.0)]] = Field(
        default_factory=lambda: [0.0] * 8,
        min_length=8,
        max_length=8,
    )
    tts_index25_use_random: bool = False
    tts_index25_interval_silence_ms: int = Field(default=200, ge=0, le=2_000)
    tts_index25_max_text_tokens: int = Field(default=120, ge=20, le=600)
    tts_index25_duration_factor: float = Field(default=1.0, ge=0.5, le=2.0)
    tts_index25_text_normalization: bool = True
    tts_index25_do_sample: bool = True
    tts_index25_temperature: float = Field(default=0.8, gt=0.0, le=2.0)
    tts_index25_top_p: float = Field(default=0.8, gt=0.0, le=1.0)
    tts_index25_top_k: int = Field(default=30, ge=0, le=100)
    tts_index25_num_beams: int = Field(default=3, ge=1, le=10)
    tts_index25_repetition_penalty: float = Field(default=10.0, ge=0.1, le=20.0)
    tts_index25_length_penalty: float = Field(default=0.0, ge=-2.0, le=2.0)
    tts_index25_max_mel_tokens: int = Field(default=1_500, ge=100, le=1_815)
    tts_gpt_top_k: int = Field(default=15, ge=1, le=100)
    tts_gpt_text_split_method: str = "cut5"
    tts_gpt_sample_steps: int = Field(default=32, ge=1, le=64)
    tts_cosyvoice_mode: Literal["zero_shot", "cross_lingual"] = "zero_shot"
    # Long ellipses make zero-shot TTS pause for a second or more per line.
    tts_normalize_pauses: bool = True
    tts_spoken_normalization: bool = True
    tts_pronunciation_glossary: str = ""
    # Ask the translator for lines that fit the source timing (B6).  The rate is
    # Chinese characters per second; English uses 0.6 of it as words per second.
    translation_length_budget: bool = True
    translation_chars_per_second: float = Field(default=4.5, ge=2.0, le=12.0)
    # Reject empty, truncated, runaway or clipped dubs and regenerate them.
    tts_quality_check: bool = True
    tts_asr_quality_check: bool = True
    tts_fit_source_duration: bool = True
    tts_dual_voice_anchor: bool = True
    tts_clone_mode: Literal["stable_reference", "reference_only"] = "stable_reference"
    tts_reference_sentence_id: str | None = None
    tts_whisper_reference_sentence_id: str | None = None

    chinese_dubbing_offset_ms: int = Field(
        default=DEFAULT_CHINESE_DUBBING_OFFSET_MS,
        ge=-30_000,
        le=30_000,
    )
    chinese_max_auto_speed: float = Field(
        default=DEFAULT_CHINESE_MAX_AUTO_SPEED,
        ge=1.0,
        le=MAX_CHINESE_AUTO_SPEED,
    )
    chinese_dubbing_timing_mode: Literal["fit_window", "sequential", "fit_then_shift"] = (
        "fit_then_shift"
    )
    chinese_gain_db: float = Field(default=0.0, ge=-40.0, le=20.0)
    normalize_chinese_loudness: bool = True
    match_source_loudness: bool = True
    chinese_relative_loudness_db: float = Field(
        default=DEFAULT_CHINESE_RELATIVE_LOUDNESS_DB,
        ge=-24.0,
        le=24.0,
    )
    chinese_min_active_rms_dbfs: float = Field(default=-42.0, ge=-60.0, le=-20.0)
    chinese_target_active_rms_dbfs: float = Field(default=-30.0, ge=-50.0, le=-16.0)
    chinese_max_loudness_boost_db: float = Field(default=12.0, ge=0.0, le=30.0)
    chinese_line_peak_dbfs: float = Field(default=-6.0, ge=-20.0, le=-1.0)
    chinese_stem_peak_dbfs: float = Field(default=-3.0, ge=-12.0, le=-0.1)
    chinese_fade_ms: float = Field(default=8.0, ge=0.0, le=100.0)
    replacement_chinese_gain_db: float = Field(default=0.0, ge=-40.0, le=20.0)
    replacement_normalize_chinese_loudness: bool = True
    replacement_match_source_loudness: bool = True
    replacement_chinese_relative_loudness_db: float = Field(default=0.0, ge=-24.0, le=24.0)
    replacement_chinese_min_active_rms_dbfs: float = Field(default=-42.0, ge=-60.0, le=-20.0)
    replacement_chinese_target_active_rms_dbfs: float = Field(default=-20.0, ge=-50.0, le=-16.0)
    replacement_chinese_max_loudness_boost_db: float = Field(default=12.0, ge=0.0, le=30.0)
    replacement_chinese_line_peak_dbfs: float = Field(default=-6.0, ge=-20.0, le=-1.0)
    replacement_chinese_stem_peak_dbfs: float = Field(default=-3.0, ge=-12.0, le=-0.1)
    replacement_chinese_fade_ms: float = Field(default=8.0, ge=0.0, le=100.0)
    # Replacement 3.0: the dub sits on the original sentence instead of trailing it.
    replacement_scope: Literal["dubbed_speech", "all_vocals"] = "dubbed_speech"
    replacement_dubbing_offset_ms: int = Field(default=0, ge=-30_000, le=30_000)
    replacement_max_auto_speed: float = Field(default=1.25, ge=1.0, le=MAX_CHINESE_AUTO_SPEED)
    replacement_timing_mode: Literal["fit_window", "sequential", "fit_then_shift"] = (
        "fit_then_shift"
    )
    replacement_shorten_long_lines: bool = True
    replacement_voice_match_strength: float = Field(default=0.85, ge=0.0, le=1.0)
    replacement_bandwidth_extension: bool = True
    replacement_noise_fill: bool = True
    replacement_residual_suppression: float = Field(default=0.0, ge=0.0, le=1.0)
    replacement_residual_asr_check: bool = False
    # Push a voiced dub towards a whisper where the original whispers (harmonic-selective).
    replacement_whisper_match: float = Field(default=0.65, ge=0.0, le=1.0)
    chinese_channel_routing: Literal["auto", "all"] = "auto"
    mix_peak_protection: bool = True
    mix_peak_limit_dbfs: float = Field(default=-1.0, ge=-6.0, le=-0.1)
    mix_output_mode: Literal["mixed", "stem", "both"] = "both"
    # What the export step produces; a subtitles-only work never needs dubbing.
    export_audio: bool = True
    export_subtitles: Literal["bilingual", "zh", "source", "none"] = "bilingual"
    skip_japanese_fillers: bool = True
    reference_padding_seconds: float = Field(default=0.0, ge=0.0, le=2.0)
    random_seed: int = Field(default=20260722, ge=0)
    subtitle_timeline: Literal["source", "dubbing"] = "source"
    subtitle_max_chars_per_line: int = Field(default=22, ge=8, le=500)
    subtitle_min_duration_seconds: float = Field(default=1.0, ge=0.2, le=10.0)
    subtitle_max_cps: float = Field(default=18.0, ge=5.0, le=40.0)

    @field_validator("asr_moss_generation_params")
    @classmethod
    def validate_moss_generation(cls, value: str) -> str:
        return validate_moss_generation_json(value)

    @field_validator("asr_moss_prompt")
    @classmethod
    def restore_moss_prompt(cls, value: str) -> str:
        return value.strip() or MOSS_DEFAULT_PROMPT

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_index_emotion(cls, value: Any) -> Any:
        return normalize_project_settings_dict(value)

    @property
    def asr(self) -> AsrSettingsGroup:
        return build_asr_group(self)

    @property
    def translation(self) -> TranslationSettingsGroup:
        return build_translation_group(self)

    @property
    def tts(self) -> TtsSettingsGroup:
        return build_tts_group(self)

    @property
    def mix(self) -> MixSettingsGroup:
        return build_mix_group(self)

    @property
    def separation(self) -> SeparationSettingsGroup:
        return build_separation_group(self)

    @property
    def subtitles(self) -> SubtitleSettingsGroup:
        return build_subtitles_group(self)

    def mix_variant(self, replacing: bool = False) -> MixVariantSettings:
        return self.mix.variant(replacing)

    def grouped_dump(self) -> dict[str, Any]:
        return {
            "asr": self.asr.model_dump(),
            "translation": self.translation.model_dump(),
            "tts": self.tts.model_dump(),
            "mix": self.mix.model_dump(),
            "separation": self.separation.model_dump(),
            "subtitles": self.subtitles.model_dump(),
        }

    @model_validator(mode="after")
    def valid_loudness_range(self) -> ProjectSettings:
        self.asr_vad_filter = self.asr_vad_mode == "backend"
        if (
            self.normalize_chinese_loudness
            and self.match_source_loudness
            and self.chinese_min_active_rms_dbfs > self.chinese_target_active_rms_dbfs
        ):
            raise ValueError("Chinese loudness floor must not exceed its ceiling")
        if (
            self.replacement_normalize_chinese_loudness
            and self.replacement_match_source_loudness
            and self.replacement_chinese_min_active_rms_dbfs
            > self.replacement_chinese_target_active_rms_dbfs
        ):
            raise ValueError("Replacement Chinese loudness floor must not exceed its ceiling")
        if self.asr_review_enabled and not self.asr_review_models:
            raise ValueError("ASR review requires at least one comparison model")
        return self


def settings_for_source_language(
    settings: ProjectSettings,
    source_language: SourceLanguage,
) -> ProjectSettings:
    """Return settings that cannot dispatch a source to a language-incompatible ASR."""

    if source_language == "ja":
        return settings
    return ProjectSettings.model_validate(
        adapt_settings_values_for_source_language(settings.model_dump(), source_language)
    )


class SpeakerReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["project_sentence", "external"] = "project_sentence"
    sentence_id: str | None = None
    audio_path: str = ""
    audio_label: str = ""
    text: str = ""
    language: Literal["auto", "ja", "en", "zh"] = "auto"


class DubProject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = PROJECT_SCHEMA_VERSION
    app_version: str = "3.1.0"
    revision: int = Field(default=0, ge=0)
    migration_warnings: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    source: AudioInfo
    source_language: SourceLanguage = "ja"
    translation_language: Literal["zh", "en"] = "zh"
    settings: ProjectSettings = Field(default_factory=ProjectSettings)
    speaker_references: dict[str, SpeakerReference] = Field(default_factory=dict)
    sentences: list[Sentence] = Field(default_factory=list)
    asr_language: str | None = None
    asr_settings_dirty: bool = False
    chinese_stem_file: str | None = None
    output_file: str | None = None
    output_video_file: str | None = None
    subtitle_language: Literal["bilingual", "zh", "source"] = "bilingual"
    subtitle_srt_file: str | None = None
    subtitle_lrc_file: str | None = None
    subtitle_video_file: str | None = None
    # Pending "revise on request" suggestions; see translation_revision.py for the shape.
    translation_proposals: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("schema_version")
    @classmethod
    def supported_schema(cls, value: int) -> int:
        if value != PROJECT_SCHEMA_VERSION:
            raise ValueError(
                f"unsupported project schema {value}; expected {PROJECT_SCHEMA_VERSION}"
            )
        return value

    def touch(self) -> None:
        self.updated_at = datetime.now(UTC).isoformat()

    @model_validator(mode="after")
    def unique_sentence_ids(self) -> DubProject:
        ids = [sentence.id.casefold() for sentence in self.sentences]
        if len(ids) != len(set(ids)):
            raise ValueError("sentence IDs must be unique (case insensitive)")
        return self


def manifest_path(path: str | os.PathLike[str] | None) -> Path:
    if path is None:
        raise ProjectError("请先新建或打开项目。")
    raw = os.fspath(path)
    if isinstance(raw, str):
        value = raw.strip(" \t\r\n\ufeff\u200b")
        quote_pairs = {
            '"': '"',
            "'": "'",
            "`": "`",
            "“": "”",
            "‘": "’",
            "「": "」",
            "『": "』",
        }
        for _ in range(4):
            closing = quote_pairs.get(value[:1])
            if closing is None or not value.endswith(closing) or len(value) < 2:
                break
            value = value[1:-1].strip(" \t\r\n\ufeff\u200b")
        if not value:
            raise ProjectError("请先新建或打开项目。")
        raw = value
    candidate = Path(raw).expanduser().resolve()
    if candidate.is_dir():
        candidate = candidate / "project.json"
    return candidate


def load_project(path: str | os.PathLike[str] | None) -> tuple[DubProject, Path]:
    manifest = manifest_path(path)
    if not manifest.is_file():
        raise ProjectError(f"找不到项目文件：{manifest}")
    try:
        data: dict[str, Any] = json.loads(manifest.read_text(encoding="utf-8"))
        data = _migrate_project_payload(data)
        project = DubProject.model_validate(data)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise ProjectError(f"无法读取项目文件 {manifest}: {exc}") from exc
    return project, manifest.parent


def save_project(project: DubProject, project_dir: str | os.PathLike[str]) -> Path:
    project.settings.validate_mix_dependencies()
    ids = [sentence.id.casefold() for sentence in project.sentences]
    if len(ids) != len(set(ids)):
        raise ProjectError("sentence IDs must be unique (case insensitive)")
    directory = Path(project_dir).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / "project.json"
    lock_path = directory / ".project.lock"
    with exclusive_file_lock(lock_path):
        current_revision = 0
        current_payload: dict[str, Any] | None = None
        if destination.is_file():
            try:
                loaded = json.loads(destination.read_text(encoding="utf-8"))
                if not isinstance(loaded, dict):
                    raise ValueError("project manifest root must be an object")
                current_payload = loaded
                current_revision = int(current_payload.get("revision", 0))
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                raise ProjectError(f"现有项目文件损坏，拒绝覆盖：{destination}") from exc
        if current_revision != project.revision:
            raise ProjectConflictError(
                "项目已被另一个窗口或命令修改。请重新加载项目后再保存；"
                f"当前版本 {project.revision}，磁盘版本 {current_revision}。"
            )
        if (
            current_payload is not None
            and int(current_payload.get("schema_version", 1)) < PROJECT_SCHEMA_VERSION
        ):
            backup_dir = directory / "backups"
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            old_schema = int(current_payload.get("schema_version", 1))
            backup = backup_dir / f"project-schema-v{old_schema}-{stamp}.json"
            if not backup.exists():
                atomic_write_text(
                    backup,
                    json.dumps(current_payload, ensure_ascii=False, indent=2) + "\n",
                )
        previous_revision = project.revision
        previous_updated_at = project.updated_at
        project.touch()
        project.revision += 1
        payload = project.model_dump_json(indent=2, exclude_none=False) + "\n"
        try:
            atomic_write_text(destination, payload)
        except Exception:
            project.revision = previous_revision
            project.updated_at = previous_updated_at
            raise
    return destination


def _migrate_project_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Compatibility wrapper around ``project_migration.migrate_project_payload``."""

    return migrate_project_payload(data)
