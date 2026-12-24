from __future__ import annotations

import json
import os
import shutil
import uuid
from collections.abc import Collection
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from . import local_translation
from .audio import probe_audio, sha256_file
from .constants import (
    INDEXTTS25_REQUIRED_DIRS,
    INDEXTTS25_REQUIRED_FILES,
    INDEXTTS_REQUIRED_DIRS,
    INDEXTTS_REQUIRED_FILES,
)
from .errors import ProjectError
from .languages import SourceLanguage, SpeechSourceLanguage
from .models import ProjectSettings
from .platforms import (
    current_platform,
    portable_home,
    runtime_executable_candidates,
    user_config_dir,
)
from .storage import atomic_write_text, exclusive_file_lock

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "deepseek": {
        "label": "DeepSeek（推荐）",
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-flash",
        "models": ["deepseek-flash", "deepseek-v4-pro"],
        "env": "DEEPSEEK_API_KEY",
        "help": "OpenAI 兼容接口。默认使用 DeepSeek Flash，并强制逐句 JSON 输出。",
    },
    # Runs the model on this computer; see local_translation.py.
    "local_llm": {
        "label": "本地翻译（不联网）",
        "base_url": "",
        "default_model": local_translation.DEFAULT_MODEL,
        "models": list(local_translation.MODELS),
        "env": "",
        "help": "在本机翻译，台词不会发出去，也不用 Key。要先下载翻译模型。",
        "key_optional": True,
    },
    "bailian": {
        "label": "阿里云百炼",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen3.6-flash",
        "models": ["qwen3.6-flash", "qwen3.6-plus", "deepseek-v4-flash"],
        "env": "DASHSCOPE_API_KEY",
        "help": "使用百炼 OpenAI 兼容接口。API Key 必须与所选地域和基础地址一致。",
    },
    "doubao": {
        "label": "豆包（火山方舟）",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "default_model": "doubao-seed-2-0-lite-260215",
        "models": [
            "doubao-seed-2-0-lite-260215",
            "doubao-seed-2-0-pro-260215",
            "doubao-seed-2-0-mini-260215",
        ],
        "env": "ARK_API_KEY",
        "help": "使用火山方舟 OpenAI 兼容接口；也可以填写控制台中自己的推理接入点 ID。",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-5.6-sol",
        "models": ["gpt-5.6-sol", "gpt-5.6-terra", "gpt-5.6-luna", "gpt-5.4"],
        "env": "OPENAI_API_KEY",
        "help": (
            "使用 OpenAI Chat Completions。Sol 质量优先，Terra 平衡质量与成本，Luna 适合"
            "高吞吐；模型下拉框允许直接输入账号可用的其他模型 ID。"
        ),
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "base_url": "https://api.anthropic.com",
        "default_model": "claude-fable-5",
        "models": [
            "claude-fable-5",
            "claude-opus-4-8",
            "claude-sonnet-5",
            "claude-haiku-4-5",
        ],
        "env": "ANTHROPIC_API_KEY",
        "help": "使用 Claude Messages API。Fable/Opus 质量优先，Sonnet 更均衡，Haiku 更快。",
    },
    "gemini": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-3.6-flash",
        "models": [
            "gemini-3.6-flash",
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
            "gemini-3.1-pro-preview",
        ],
        "env": "GEMINI_API_KEY",
        "help": "使用 Gemini generateContent 与 JSON 输出。可输入其他有效 Gemini 模型 ID。",
    },
    "openai_compatible": {
        "label": "通用翻译 API（OpenAI-compatible）",
        "base_url": "http://127.0.0.1:11434/v1",
        "default_model": "local-model",
        "models": ["local-model", "qwen3:30b-a3b", "gpt-oss:20b"],
        "env": "OPENAI_COMPATIBLE_API_KEY",
        "help": "适用于 Ollama、LM Studio、vLLM 等。程序只调用接口，不会下载或启动模型。",
        "key_optional": True,
    },
    "sensenova": {
        "label": "商汤日日新 SenseNova",
        "base_url": "https://api.sensenova.cn/compatible-mode/v2",
        "default_model": "SenseNova-V6.5-Turbo",
        "models": ["SenseNova-V6.5-Turbo", "SenseNova-V6.5-Pro", "SenseChat-5"],
        "env": "SENSENOVA_API_KEY",
        "help": (
            "使用商汤 OpenAI 兼容接口。结构化翻译会显式设置 reasoning_effort=none，"
            "避免思维链占用输出并干扰 JSON。"
        ),
    },
    "deepl": {
        "label": "DeepL API",
        "base_url": "https://api.deepl.com",
        "default_model": "prefer_quality_optimized",
        "models": ["prefer_quality_optimized", "quality_optimized", "latency_optimized"],
        "env": "DEEPL_API_KEY",
        "help": "专业机器翻译 API。Free 用户把地址改为 https://api-free.deepl.com。",
    },
    "google_translate": {
        "label": "Google Cloud Translation",
        "base_url": "https://translation.googleapis.com/language/translate/v2",
        "default_model": "nmt",
        "models": ["nmt", "base"],
        "env": "GOOGLE_TRANSLATE_API_KEY",
        "help": "Cloud Translation Basic v2，支持 API Key；逐句翻译，不使用大模型 Prompt。",
    },
    "microsoft_translate": {
        "label": "Microsoft Azure Translator",
        "base_url": "https://api.cognitive.microsofttranslator.com",
        "default_model": "general",
        "models": ["general"],
        "env": "AZURE_TRANSLATOR_KEY",
        "help": "Azure Translator Text v3。区域资源还需要填写订阅区域。",
    },
}

_PORTABLE_PATH_TOKEN = "${ASMR_DUBBER_HOME}"
_PORTABLE_PATH_FIELDS = (
    "projects_root",
    "tts_model_path",
    "tts_config_path",
    "tts_external_reference_audio",
    "tts_index_external_emotion_audio",
    "tts_index25_model_path",
    "tts_index25_config_path",
)


def _is_legacy_builtin_translation_prompt(value: str) -> bool:
    """Recognize packaged prompts saved verbatim by releases before 0.7.0."""

    normalized = " ".join(value.replace("\r\n", "\n").split())
    if _is_packaged_translation_prompt(normalized):
        return True
    if not normalized.endswith(
        '{"translations":[{"id":"s000001","zh":"中文台词；无实义时为空字符串"}]}'
    ):
        return False
    return normalized.startswith(
        (
            "你是日语音声、广播剧和 ASMR 的简体中文配音翻译。",
            "你是音声、广播剧和 ASMR 的简体中文配音翻译。",
            "你负责把日语音声、广播剧和 ASMR 台词翻译成简体中文配音稿。",
            "你负责把英语音声、广播剧和 ASMR 台词翻译成简体中文配音稿。",
            "你负责把中文音声、广播剧和 ASMR 台词翻译成简体中文配音稿。",
        )
    )


def _is_packaged_translation_prompt(normalized: str) -> bool:
    """Recognize a rendered packaged prompt, whichever sound policy it was rendered for."""

    from .translation import SOUND_POLICIES, default_translation_prompt
    from .translation_prompts import GUIDANCE_RULE

    prompts = [
        default_translation_prompt(language, "zh", policy)
        for language in ("ja", "en", "zh")
        for policy in SOUND_POLICIES
    ]
    # Copies saved before 3.1.0 have no guidance rule.
    prompts += [prompt.replace(GUIDANCE_RULE, "") for prompt in prompts]
    return any(normalized == " ".join(prompt.split()) for prompt in prompts)


class UserSettings(ProjectSettings):
    """Portable global defaults plus paths that do not belong to a project."""

    model_config = ConfigDict(extra="ignore")

    projects_root: str = ""
    huggingface_endpoint: str = ""
    pypi_index_url: str = ""
    default_source_language: SpeechSourceLanguage = "ja"
    # Version 1 repairs the old UI behavior that could leave IndexTTS2 on the
    # hidden CPU value after Edge TTS had been selected automatically.
    tts_device_selection_version: int = Field(default=0, ge=0)
    translation_prompt_ja: str = ""
    translation_prompt_en: str = ""
    translation_prompt_zh: str = ""
    autoflow_output_folder_name: str = "AutoFlow输出"
    autoflow_default_mode: Literal["audio", "video_normal", "video_harmonized"] = "video_normal"
    autoflow_default_layout: Literal["merged", "separate", "both"] = "merged"
    autoflow_default_content: Literal[
        "dubbing", "replacement", "both", "source_subtitles", "subtitles"
    ] = "both"
    autoflow_include_bonus: bool = False
    autoflow_background_policy: Literal["auto", "black"] = "auto"
    autoflow_embed_subtitles: bool = True
    autoflow_subtitle_language: Literal["bilingual", "source", "zh"] = "bilingual"
    autoflow_subtitle_naming: Literal["original", "standard", "custom"] = "original"
    autoflow_subtitle_custom_name: str = "字幕"
    autoflow_original_hard_subtitles: bool = False
    autoflow_timestamp_footer_position: Literal["before", "after"] = "after"
    autoflow_translate_work_title: bool = True
    autoflow_translate_track_titles: bool = True
    autoflow_reference_wait_enabled: bool = True
    autoflow_reference_wait_seconds: int = Field(default=60, ge=1, le=3600)
    autoflow_preferred_audio_formats: str = "wav,flac,ape,m4a,mp3"
    autoflow_harmonized_volume_reduction_db: float = Field(default=10.0, ge=0.0, le=60.0)
    autoflow_harmonized_delay_minutes: float = Field(default=20.0, ge=0.0, le=1440.0)
    autoflow_timestamp_footer: str = (
        "双语音声制作器：BV1f43G6YEov\n"
        "内嵌字幕和配音为本地 AI 生成，内容仅供参考。\n"
        "仅供日语学习，有能力请购买正版支持。"
    )

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_fields(cls, value: Any) -> Any:
        if isinstance(value, dict):
            value = dict(value)
            legacy_prompt = str(value.get("translation_prompt", "") or "").strip()
            if _is_legacy_builtin_translation_prompt(legacy_prompt):
                legacy_prompt = ""
            for language in ("ja", "en"):
                field = f"translation_prompt_{language}"
                if _is_legacy_builtin_translation_prompt(str(value.get(field, "") or "")):
                    value[field] = ""
            if legacy_prompt:
                value.setdefault("translation_prompt_ja", legacy_prompt)
                value.setdefault("translation_prompt_en", legacy_prompt)
                value["translation_prompt"] = ""
            if (
                "chinese_target_active_rms_dbfs" not in value
                and "chinese_max_active_rms_dbfs" in value
            ):
                value["chinese_target_active_rms_dbfs"] = value["chinese_max_active_rms_dbfs"]
            if "asr_backend" in value and value.get("asr_backend") not in {
                "cohere_transcribe_2",
                "moss_transcribe_diarize",
                "generic_asr_api",
                "parakeet_nemo",
                "kotoba_whisper",
                "faster_whisper",
                "qwen3_asr",
                "anime_whisper",
            }:
                value["asr_backend"] = "parakeet_nemo"
                value["asr_model"] = "grider-transwithai/parakeet-ctc-1.1b-ja::parakeet-ja-gal.nemo"
            if "tts_backend" in value and value.get("tts_backend") not in {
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
            }:
                value["tts_backend"] = "indextts2"
                value["tts_model"] = "IndexTTS2"
        return value

    def translation_prompt_for(self, source_language: SpeechSourceLanguage) -> str:
        return getattr(self, f"translation_prompt_{source_language}")

    def to_project_settings(
        self,
        base: ProjectSettings | None = None,
        *,
        source_language: SourceLanguage | None = None,
    ) -> ProjectSettings:
        values = base.model_dump() if base is not None else {}
        values.update(
            {
                name: getattr(self, name)
                for name in ProjectSettings.model_fields
                if base is None
                or name not in {"tts_reference_sentence_id", "tts_whisper_reference_sentence_id"}
            }
        )
        language = source_language or self.default_source_language
        values["translation_prompt"] = self.translation_prompt_for(language)
        return ProjectSettings.model_validate(values)


class _Secrets(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_keys: dict[str, str] = Field(default_factory=dict)
    service_keys: dict[str, str] = Field(default_factory=dict)


def config_dir() -> Path:
    return user_config_dir()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProjectError(f"无法读取本地设置 {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ProjectError(f"本地设置格式无效：{path}")
    home = portable_home()
    for field in _PORTABLE_PATH_FIELDS:
        raw = value.get(field)
        if isinstance(raw, str) and raw.startswith(_PORTABLE_PATH_TOKEN):
            relative = raw[len(_PORTABLE_PATH_TOKEN) :].lstrip("/\\")
            value[field] = str(home / Path(relative))
    return value


def _portable_json_payload(payload: dict[str, Any]) -> dict[str, Any]:
    encoded = dict(payload)
    home = portable_home()
    for field in _PORTABLE_PATH_FIELDS:
        raw = encoded.get(field)
        if not isinstance(raw, str) or not raw.strip():
            continue
        try:
            relative = Path(raw).expanduser().resolve().relative_to(home.resolve())
        except (OSError, ValueError):
            continue
        suffix = relative.as_posix()
        encoded[field] = (
            _PORTABLE_PATH_TOKEN if suffix == "." else f"{_PORTABLE_PATH_TOKEN}/{suffix}"
        )
    return encoded


def _write_private_json(path: Path, payload: dict[str, Any]) -> None:
    windows = current_platform().is_windows
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        if not windows:
            path.parent.chmod(0o700)
        with exclusive_file_lock(path.with_name(f".{path.name}.lock")):
            atomic_write_text(
                path,
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                mode=0o600,
            )
    except OSError as exc:
        raise ProjectError(f"无法保存本地设置 {path}: {exc}") from exc


def _write_private_json_unlocked(path: Path, payload: dict[str, Any]) -> None:
    try:
        atomic_write_text(
            path,
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            mode=0o600,
        )
    except OSError as exc:
        raise ProjectError(f"无法保存本地设置 {path}: {exc}") from exc


_LOCAL_CLONING_BACKENDS = ("indextts2", "indextts2_5")


def _indextts_ready(settings: UserSettings, backend: str) -> bool:
    if backend == "indextts2":
        model, executable = settings.tts_model_path, "indextts2"
        files, folders = INDEXTTS_REQUIRED_FILES, INDEXTTS_REQUIRED_DIRS
    else:
        model, executable = settings.tts_index25_model_path, "python"
        files, folders = INDEXTTS25_REQUIRED_FILES, INDEXTTS25_REQUIRED_DIRS
    directory = Path(model).expanduser().resolve()
    return (
        any(path.is_file() for path in runtime_executable_candidates(directory.parent, executable))
        and all((directory / name).is_file() for name in files)
        and all((directory / name).is_dir() for name in folders)
    )


def _unchosen_tts(settings: UserSettings) -> UserSettings:
    """Nobody chose a dubbing model: use the installed one, or the one this card suits."""

    installed = [
        backend for backend in _LOCAL_CLONING_BACKENDS if _indextts_ready(settings, backend)
    ]
    if len(installed) > 1:
        from .runtime_specs import recommended_tts_backend

        installed = [recommended_tts_backend()]
    if not installed or installed[0] == settings.tts_backend:
        return settings
    from .model_registry import TTS_BACKENDS

    spec = TTS_BACKENDS[installed[0]]
    return settings.model_copy(update={"tts_backend": spec.id, "tts_model": spec.default_model})


def load_user_settings() -> UserSettings:
    path = config_dir() / "settings.json"
    try:
        payload = _read_json(path)
        settings = UserSettings.model_validate(payload)
    except ValidationError as exc:
        raise ProjectError(f"本地设置校验失败 {path}: {exc}") from exc
    if "asr_backend" not in payload:
        # anime-whisper is the recommended default, but a fresh or core install
        # does not have it yet.  Nobody chose it, so quietly use Parakeet until
        # the model is installed; an explicit choice is never replaced.
        from .runtime_manager import asr_default_fallback

        fallback = asr_default_fallback(settings.asr_backend, settings.asr_model)
        if fallback is not None:
            settings = settings.model_copy(
                update={"asr_backend": fallback[0], "asr_model": fallback[1]}
            )
    if settings.tts_backend in _LOCAL_CLONING_BACKENDS:
        # Keep the selected local IndexTTS backend when it is usable, but
        # do not leave a fresh/core installation pointing at a missing runtime.
        from .model_registry import TTS_BACKENDS

        if "tts_backend" not in payload:
            settings = _unchosen_tts(settings)
        ready = settings.tts_backend in _LOCAL_CLONING_BACKENDS and _indextts_ready(
            settings, settings.tts_backend
        )
        if not ready and "tts_backend" not in payload:
            edge = TTS_BACKENDS["edge_tts"]
            settings = settings.model_copy(
                update={
                    "tts_backend": edge.id,
                    "tts_model": edge.default_model,
                    "tts_voice": edge.default_voice,
                    "tts_api_base_url": "",
                    "tts_device": "cpu",
                }
            )
        elif ready and settings.tts_device_selection_version < 1:
            # Releases before 1.1.2 could save ``cpu`` merely because the
            # missing-runtime fallback had shown Edge TTS. Repair that stale
            # value once on NVIDIA systems, while preserving an explicit CPU
            # choice after the user next saves settings.
            from .runtime_manager import detect_hardware

            settings = settings.model_copy(
                update={
                    "tts_device": detect_hardware().recommended_device,
                    "tts_device_selection_version": 1,
                }
            )
    _sync_managed_env_var("HF_ENDPOINT", settings.huggingface_endpoint)
    _sync_managed_env_var("UV_DEFAULT_INDEX", settings.pypi_index_url)
    return settings


_MANAGED_ENV_VARS: dict[str, tuple[str, str | None]] = {}


def _sync_managed_env_var(name: str, value: str) -> None:
    entry = _MANAGED_ENV_VARS.get(name)
    current = os.environ.get(name)
    if value:
        previous = entry[1] if entry is not None and current == entry[0] else current
        os.environ[name] = value
        _MANAGED_ENV_VARS[name] = (value, previous)
    elif entry is not None:
        _MANAGED_ENV_VARS.pop(name, None)
        if current == entry[0]:
            if entry[1] is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = entry[1]


# What load_user_settings fills in while the recommended model is not installed yet.
_STAND_INS = {
    "asr_backend": ("asr_model",),
    "tts_backend": ("tts_model", "tts_voice", "tts_api_base_url", "tts_device"),
}


def save_user_settings(settings: UserSettings, *, changed: Collection[str] | None = None) -> Path:
    """Save every setting; ``changed`` names the ones the user just set.

    A stand-in for a missing recommended model is left out unless it was chosen,
    so the recommended model takes over once it has been downloaded.
    """
    settings.validate_mix_dependencies()
    path = config_dir() / "settings.json"
    payload = settings.model_dump()
    if changed is not None:
        saved = _read_json(path)
        for backend, others in _STAND_INS.items():
            fields = (backend, *others)
            standing_in = payload[backend] != UserSettings.model_fields[backend].default
            if standing_in and backend not in saved and not set(fields) & set(changed):
                for name in fields:
                    del payload[name]
    _write_private_json(path, _portable_json_payload(payload))
    return path


def _load_secrets() -> _Secrets:
    path = config_dir() / "secrets.json"
    try:
        return _Secrets.model_validate(_read_json(path))
    except ValidationError as exc:
        raise ProjectError(f"本地密钥文件校验失败 {path}: {exc}") from exc


def _update_secrets(mutator: Any) -> Path:
    path = config_dir() / "secrets.json"
    with exclusive_file_lock(path.with_name(".secrets.json.lock")):
        try:
            secrets = _Secrets.model_validate(_read_json(path))
        except ValidationError as exc:
            raise ProjectError(f"本地密钥文件校验失败 {path}: {exc}") from exc
        mutator(secrets)
        _write_private_json_unlocked(path, secrets.model_dump())
    return path


def saved_api_key(provider: str) -> str:
    return _load_secrets().api_keys.get(provider, "").strip()


def save_api_key(provider: str, api_key: str) -> Path:
    provider = provider.strip()
    key = api_key.strip()
    if provider not in PROVIDER_PRESETS:
        raise ProjectError(f"未知翻译服务：{provider}")
    if not key:
        raise ProjectError("API Key 为空；如需删除，请使用“清除当前服务密钥”。")
    return _update_secrets(lambda secrets: secrets.api_keys.__setitem__(provider, key))


def clear_api_key(provider: str) -> None:
    _update_secrets(lambda secrets: secrets.api_keys.pop(provider, None))


def saved_service_key(service: str) -> str:
    return _load_secrets().service_keys.get(service.strip(), "").strip()


def save_service_key(service: str, api_key: str) -> Path:
    service_id = service.strip()
    key = api_key.strip()
    if not service_id or not key:
        raise ProjectError("服务名称和 API Key 均不能为空。")
    return _update_secrets(lambda secrets: secrets.service_keys.__setitem__(service_id, key))


def clear_service_key(service: str) -> None:
    service_id = service.strip()
    _update_secrets(lambda secrets: secrets.service_keys.pop(service_id, None))


def service_key_status(service: str, required: bool = False) -> str:
    if saved_service_key(service):
        return "API Key 已以便携式明文保存在程序目录中；删除程序文件夹时会一并删除。"
    return "当前服务尚未保存 API Key。" if required else "当前本地服务通常不需要 API Key。"


def store_reference_audio(source: str | os.PathLike[str]) -> Path:
    """Persist a Gradio upload below the current user's private config directory."""
    candidate = Path(source).expanduser().resolve()
    if not candidate.is_file():
        raise ProjectError(f"找不到外部参考音频：{candidate}")
    try:
        probe_audio(candidate)
    except Exception as exc:
        raise ProjectError(f"外部参考音频无法读取：{candidate}: {exc}") from exc
    suffix = candidate.suffix.lower()
    if not suffix or len(suffix) > 10:
        suffix = ".wav"
    reference_dir = config_dir() / "references"
    reference_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not current_platform().is_windows:
        reference_dir.chmod(0o700)
    destination = reference_dir / f"{sha256_file(candidate)}{suffix}"
    if not destination.is_file():
        temporary = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
        try:
            shutil.copy2(candidate, temporary)
            if not current_platform().is_windows:
                temporary.chmod(0o600)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
    if not current_platform().is_windows:
        destination.chmod(0o600)
    return destination.resolve()


def resolve_api_key(provider: str, supplied: str | None = None) -> str:
    preset = PROVIDER_PRESETS.get(provider)
    if preset is None:
        raise ProjectError(f"未知翻译服务：{provider}")
    key = (supplied or "").strip() or saved_api_key(provider)
    env_name = str(preset.get("env", ""))
    key = key or os.getenv(env_name, "").strip()
    if not key and not preset.get("key_optional", False):
        raise ProjectError(f"{preset['label']} 尚未保存 API Key；请前往设置 → 在线服务。")
    return key


def api_key_status(provider: str) -> str:
    preset = PROVIDER_PRESETS.get(provider, {})
    key = saved_api_key(provider)
    if key:
        return (
            f"已将 {preset.get('label', provider)} 的 API Key 以便携式明文保存在程序目录中；"
            "删除程序文件夹时会一并删除。"
        )
    if preset.get("key_optional", False):
        return "当前服务可不填写 API Key；如服务端要求认证，也可以保存。"
    return "当前服务尚未保存 API Key。"
