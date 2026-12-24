import json
import os
import stat
from pathlib import Path

from asmr_dubber.services import settings as settings_service
from asmr_dubber.user_settings import (
    PROVIDER_PRESETS,
    UserSettings,
    api_key_status,
    clear_api_key,
    load_user_settings,
    save_api_key,
    save_user_settings,
    saved_api_key,
    store_reference_audio,
)


def test_settings_and_provider_keys_are_private_and_separate(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    settings = UserSettings(
        projects_root=str(Path.home() / "projects"),
        translation_provider="openai",
        translation_model="gpt-5.2",
        translation_base_url="https://api.openai.com/v1",
        huggingface_endpoint="https://models.example.test",
        pypi_index_url="https://packages.example.test/simple",
    )
    settings_path = save_user_settings(settings)
    secrets_path = save_api_key("openai", "private-test-key")

    assert load_user_settings().translation_model == "gpt-5.2"
    assert load_user_settings().huggingface_endpoint == "https://models.example.test"
    assert os.environ["HF_ENDPOINT"] == "https://models.example.test"
    assert saved_api_key("openai") == "private-test-key"
    assert "private-test-key" not in settings_path.read_text(encoding="utf-8")
    # POSIX bits do not represent Windows ACLs, including a Windows-mounted
    # directory reached through WSL. Only assert modes when this filesystem
    # reports chmod changes.
    settings_path.chmod(0o600)
    reports_posix_modes = stat.S_IMODE(settings_path.stat().st_mode) == 0o600
    if os.name != "nt" and reports_posix_modes:
        assert stat.S_IMODE(settings_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(secrets_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(secrets_path.parent.stat().st_mode) == 0o700
    assert "便携式明文保存在程序目录" in api_key_status("openai")

    clear_api_key("openai")
    assert saved_api_key("openai") == ""


def test_portable_paths_are_saved_relative_to_application_home(
    tmp_path: Path,
    monkeypatch,
) -> None:
    home = tmp_path / "app" / ".asmr-dubber"
    monkeypatch.setenv("ASMR_DUBBER_HOME", str(home))
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(home / "config"))
    settings = UserSettings(
        projects_root=str(home / "projects"),
        tts_model_path=str(home / "runtimes" / "index-tts" / "checkpoints"),
        tts_index_external_emotion_audio=str(home / "config" / "references" / "emotion.wav"),
    )

    path = save_user_settings(settings)
    payload = path.read_text(encoding="utf-8")

    assert "${ASMR_DUBBER_HOME}/projects" in payload
    assert "${ASMR_DUBBER_HOME}/config/references/emotion.wav" in payload
    assert str(home) not in payload
    assert load_user_settings().projects_root == str(home / "projects")


def test_autoflow_defaults_round_trip_with_portable_settings(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    settings = UserSettings(
        autoflow_output_folder_name="批量成品",
        autoflow_default_mode="audio",
        autoflow_default_layout="both",
        autoflow_include_bonus=True,
        autoflow_background_policy="black",
        autoflow_embed_subtitles=False,
        autoflow_translate_work_title=False,
        autoflow_translate_track_titles=True,
        autoflow_preferred_audio_formats="flac,wav,mp3",
    )

    save_user_settings(settings)
    restored = load_user_settings()

    assert restored.autoflow_output_folder_name == "批量成品"
    assert restored.autoflow_default_mode == "audio"
    assert restored.autoflow_default_layout == "both"
    assert restored.autoflow_include_bonus is True
    assert restored.autoflow_background_policy == "black"
    assert restored.autoflow_embed_subtitles is False
    assert restored.autoflow_translate_work_title is False
    assert restored.autoflow_translate_track_titles is True
    assert restored.autoflow_preferred_audio_formats == "flac,wav,mp3"
    assert "autoflow_transcript_policy" not in restored.model_fields_set


def test_user_settings_copy_all_material_options_to_project() -> None:
    settings = UserSettings(
        chinese_dubbing_offset_ms=-400,
        chinese_max_auto_speed=1.35,
        chinese_gain_db=-2.0,
        match_source_loudness=True,
        chinese_relative_loudness_db=-1.5,
        chinese_min_active_rms_dbfs=-44.0,
        chinese_max_active_rms_dbfs=-31.0,
        translation_provider="anthropic",
        translation_model="claude-sonnet-5",
        translation_base_url="https://api.anthropic.com",
        tts_index_speaker_source="sentence_reference",
        tts_index_emotion_source="text",
        tts_index_emo_text="轻柔",
    )
    project = settings.to_project_settings()
    assert project.chinese_dubbing_offset_ms == -400
    assert project.chinese_max_auto_speed == 1.35
    assert project.chinese_relative_loudness_db == -1.5
    assert project.chinese_min_active_rms_dbfs == -44.0
    assert project.chinese_target_active_rms_dbfs == -31.0
    assert project.translation_provider == "anthropic"
    assert project.translation_model == "claude-sonnet-5"
    assert project.tts_index_speaker_source == "sentence_reference"
    assert project.tts_index_emotion_source == "text"


def test_source_language_defaults_keep_separate_translation_prompts() -> None:
    settings = UserSettings(
        default_source_language="en",
        translation_prompt_ja="日语自定义",
        translation_prompt_en="English custom",
    )

    assert settings.to_project_settings(source_language="ja").translation_prompt == "日语自定义"
    assert settings.to_project_settings(source_language="en").translation_prompt == "English custom"


def test_legacy_global_translation_prompt_is_preserved_for_both_languages() -> None:
    settings = UserSettings.model_validate({"translation_prompt": "旧版自定义"})

    assert settings.translation_prompt == ""
    assert settings.translation_prompt_ja == "旧版自定义"
    assert settings.translation_prompt_en == "旧版自定义"


def test_legacy_packaged_prompt_is_not_migrated_as_a_custom_english_prompt() -> None:
    legacy = (
        "你是日语音声、广播剧和 ASMR 的简体中文配音翻译。\n"
        "规则内容。\n"
        '{"translations":[{"id":"s000001","zh":"中文台词；无实义时为空字符串"}]}'
    )
    settings = UserSettings.model_validate({"translation_prompt": legacy})

    assert settings.translation_prompt_ja == ""
    assert settings.translation_prompt_en == ""


def test_default_relative_chinese_loudness_matches_saved_project_default() -> None:
    settings = UserSettings()

    assert settings.chinese_relative_loudness_db == -4.0
    assert settings.to_project_settings().chinese_relative_loudness_db == -4.0


def test_legacy_user_setting_migrates_index_text_emotion() -> None:
    settings = UserSettings.model_validate({"tts_index_use_emo_text": True})

    assert settings.tts_index_emotion_source == "text"


def test_model_backends_and_external_reference_are_copied_to_project(
    tmp_path: Path, monkeypatch
) -> None:
    import numpy as np
    import soundfile as sf

    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    upload = tmp_path / "voice.wav"
    sf.write(upload, np.zeros(16_000, dtype=np.float32), 16_000, subtype="FLOAT")
    stored_reference = store_reference_audio(upload)
    settings = UserSettings(
        asr_backend="faster_whisper",
        asr_model="large-v3",
        tts_backend="gpt_sovits",
        tts_model="GPT-SoVITS-v4",
        tts_reference_source="external",
        tts_external_reference_audio=str(stored_reference),
        tts_external_reference_text="参考テキストです。",
    )
    project = settings.to_project_settings()
    assert project.asr_backend == "faster_whisper"
    assert project.tts_backend == "gpt_sovits"
    assert project.tts_reference_source == "external"
    assert Path(project.tts_external_reference_audio).is_file()
    assert stored_reference.parent == tmp_path / "config" / "references"


def test_applying_global_defaults_preserves_project_reference_sentence() -> None:
    from asmr_dubber.models import ProjectSettings

    current = ProjectSettings(tts_reference_sentence_id="s000042")
    updated = UserSettings(chinese_dubbing_offset_ms=250).to_project_settings(current)

    assert updated.tts_reference_sentence_id == "s000042"
    assert updated.chinese_dubbing_offset_ms == 250


def test_default_translation_uses_deepseek_flash() -> None:
    settings = UserSettings()

    assert settings.translation_provider == "deepseek"
    assert settings.translation_model == "deepseek-flash"
    assert PROVIDER_PRESETS["deepseek"]["default_model"] == "deepseek-flash"
    assert PROVIDER_PRESETS["bailian"]["env"] == "DASHSCOPE_API_KEY"
    assert PROVIDER_PRESETS["doubao"]["env"] == "ARK_API_KEY"


def test_missing_indextts_defaults_to_edge_tts(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(
        "asmr_dubber.user_settings.runtime_executable_candidates",
        lambda *_args, **_kwargs: (),
    )

    settings = load_user_settings()

    assert settings.tts_backend == "edge_tts"
    assert settings.tts_model == "edge-tts"
    assert settings.tts_voice == "zh-CN-XiaoxiaoNeural"


def _without_recommended_models(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(
        "asmr_dubber.user_settings.runtime_executable_candidates",
        lambda *_args, **_kwargs: (),
    )
    monkeypatch.setattr(
        "asmr_dubber.runtime_manager.asr_default_fallback",
        lambda *_args: ("parakeet_nemo", "parakeet-test"),
    )
    return tmp_path / "config" / "settings.json"


def test_stand_in_models_are_not_saved_as_the_users_choice(tmp_path: Path, monkeypatch) -> None:
    path = _without_recommended_models(tmp_path, monkeypatch)

    # The first setup always ends with a save like this one.
    shown = settings_service.update({"onboarding_completed": True})

    assert (shown["asr_backend"], shown["tts_backend"]) == ("parakeet_nemo", "edge_tts")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert not {"asr_backend", "asr_model", "tts_backend", "tts_device"} & saved.keys()

    # Once the recommended recognition model is there, it is the default again.
    monkeypatch.setattr("asmr_dubber.runtime_manager.asr_default_fallback", lambda *_args: None)
    assert load_user_settings().asr_backend == UserSettings().asr_backend


def test_a_chosen_stand_in_stays(tmp_path: Path, monkeypatch) -> None:
    path = _without_recommended_models(tmp_path, monkeypatch)

    settings_service.update({"tts_backend": "edge_tts"})
    settings_service.update({"ui_theme": "dark"})

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["tts_backend"] == "edge_tts"
    assert "asr_backend" not in saved


def test_ready_indextts_remains_default(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    executable = tmp_path / "indextts2.exe"
    executable.touch()
    monkeypatch.setattr(
        "asmr_dubber.user_settings.runtime_executable_candidates",
        lambda *_args, **_kwargs: (executable,),
    )
    monkeypatch.setattr("asmr_dubber.user_settings.INDEXTTS_REQUIRED_FILES", frozenset())
    monkeypatch.setattr("asmr_dubber.user_settings.INDEXTTS_REQUIRED_DIRS", frozenset())

    assert load_user_settings().tts_backend == "indextts2"


def test_ready_indextts_repairs_legacy_cpu_value_once(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ASMR_DUBBER_CONFIG_DIR", str(tmp_path / "config"))
    executable = tmp_path / "indextts2.exe"
    executable.touch()
    monkeypatch.setattr(
        "asmr_dubber.user_settings.runtime_executable_candidates",
        lambda *_args, **_kwargs: (executable,),
    )
    monkeypatch.setattr("asmr_dubber.user_settings.INDEXTTS_REQUIRED_FILES", frozenset())
    monkeypatch.setattr("asmr_dubber.user_settings.INDEXTTS_REQUIRED_DIRS", frozenset())
    monkeypatch.setattr(
        "asmr_dubber.runtime_manager.detect_hardware",
        lambda: type("Hardware", (), {"recommended_device": "cuda"})(),
    )
    config = tmp_path / "config" / "settings.json"
    config.parent.mkdir(parents=True)
    config.write_text(
        json.dumps({"tts_backend": "indextts2", "tts_device": "cpu"}),
        encoding="utf-8",
    )

    migrated = load_user_settings()
    assert migrated.tts_device == "cuda"
    assert migrated.tts_device_selection_version == 1

    config.write_text(
        json.dumps(
            {
                "tts_backend": "indextts2",
                "tts_device": "cpu",
                "tts_device_selection_version": 1,
            }
        ),
        encoding="utf-8",
    )
    assert load_user_settings().tts_device == "cpu"
