import hashlib
import json
from pathlib import Path

import httpx
import numpy as np
import pytest
import soundfile as sf

from asmr_dubber import asr, asr_cohere_runner, cohere_transcribe
from asmr_dubber.cohere_worker import has_repetition_loop, patch_cjk_byte_split_words
from asmr_dubber.errors import AsmrDubberError, InstallPausedError
from asmr_dubber.models import ProjectSettings, settings_for_source_language
from asmr_dubber.services.parameters import catalog, visible
from asmr_dubber.user_settings import UserSettings


@pytest.fixture
def download_environment(tmp_path, monkeypatch):
    data = b"test-cohere-model-data"
    monkeypatch.setattr(cohere_transcribe, "model_directory", lambda: tmp_path)
    monkeypatch.setattr(
        cohere_transcribe,
        "manifest",
        lambda: {
            "revision": "test",
            "transformers_revision": "tf-rev",
            "transformers_wheel": {
                "filename": "transformers-test.whl",
                "path": "artifacts/runtimes/cohere-transcribe-2/tf-rev/transformers-test.whl",
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            },
            "files": {
                "model.safetensors": {
                    "size": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            },
        },
    )
    monkeypatch.setattr(
        cohere_transcribe,
        "download_urls",
        lambda name: [
            "https://modelscope.cn/" + name,
            "https://huggingface.co/" + name,
        ],
    )
    real_client = httpx.Client

    def route(handler):
        monkeypatch.setattr(
            cohere_transcribe.httpx,
            "Client",
            lambda **kwargs: real_client(
                transport=httpx.MockTransport(handler),
                **kwargs,
            ),
        )

    return tmp_path, data, route


def test_mirror_first_and_no_network_when_already_verified(download_environment):
    root, data, route = download_environment
    calls = []

    def handler(request):
        calls.append(request.url.host)
        return httpx.Response(200, content=data)

    route(handler)
    assert cohere_transcribe.download_model(log=lambda _: None) == root
    cohere_transcribe.download_model(log=lambda _: None)
    assert calls == ["modelscope.cn"]


def test_fallback_and_resume_when_mirror_unavailable(download_environment):
    root, data, route = download_environment
    (root / "model.safetensors.partial").write_bytes(data[:5])
    calls = []

    def handler(request):
        calls.append(request.url.host)
        if request.url.host == "modelscope.cn":
            return httpx.Response(503)
        assert request.headers["range"] == "bytes=5-"
        return httpx.Response(
            206,
            content=data[5:],
            headers={"Content-Range": f"bytes 5-{len(data) - 1}/{len(data)}"},
        )

    route(handler)
    cohere_transcribe.download_model(log=lambda _: None)
    assert calls == ["modelscope.cn", "modelscope.cn", "huggingface.co"]
    assert (root / "model.safetensors").read_bytes() == data
    assert not (root / "model.safetensors.partial").exists()


def test_corrupt_mirror_falls_back_and_never_publishes_bad_weights(download_environment):
    root, data, route = download_environment
    route(
        lambda request: httpx.Response(
            200, content=(b"x" * len(data) if request.url.host == "modelscope.cn" else data)
        )
    )
    cohere_transcribe.download_model(log=lambda _: None)
    assert (root / "model.safetensors").read_bytes() == data


def test_cancelled_download_preserves_partial(download_environment):
    root, _, route = download_environment
    partial = root / "model.safetensors.partial"
    partial.write_bytes(b"partial")
    route(lambda request: pytest.fail("cancelled downloads must not request a URL"))
    with pytest.raises(InstallPausedError):
        cohere_transcribe.download_model(cancelled=lambda: True)
    assert partial.read_bytes() == b"partial"


def test_patch_cjk_byte_split_words_groups_utf8_bytes():
    class FakeTokenizer:
        def tokenize(self, text):
            assert text == "柔らかい"
            return ["<0xE6>", "<0x9F>", "<0x94>", "ら", "か", "い"]

        def convert_tokens_to_string(self, tokens):
            if tokens == ["<0xE6>", "<0x9F>", "<0x94>"]:
                return "柔"
            return "".join(tokens)

    class FakeProcessor:
        tokenizer = FakeTokenizer()

        def _split_words(self, text, no_space):
            return text.split()

    proc = FakeProcessor()
    patch_cjk_byte_split_words(proc)
    assert proc._split_words("柔らかい", True) == ["柔", "ら", "か", "い"]
    assert proc._split_words("hello world", False) == ["hello", "world"]


def test_repetition_loop_detector_allows_normal_onomatopoeia_and_catches_runaway():
    assert not has_repetition_loop("シコシコシコシコシコシコシコ")
    assert not has_repetition_loop("むくむくむく")
    assert has_repetition_loop("好き" * 12)
    assert has_repetition_loop("好" * 20)


def test_settings_migration_and_multilingual_preservation():
    migrated = ProjectSettings.model_validate(
        {"asr_backend": "cohere_transcribe_2", "asr_model": "litagin/anime-whisper"}
    )
    assert migrated.asr_model == cohere_transcribe.MODEL_ID
    assert migrated.asr_cohere_transcript_mode == "verbatim"
    assert migrated.asr_cohere_chunk_seconds == 15.0

    for lang in ("en", "zh"):
        adapted = settings_for_source_language(migrated, lang)
        assert adapted.asr_backend == "cohere_transcribe_2"
        assert adapted.asr_model == cohere_transcribe.MODEL_ID

    user = UserSettings(asr_backend="cohere_transcribe_2", asr_model=cohere_transcribe.MODEL_ID)
    assert user.asr_backend == "cohere_transcribe_2"


def test_parameter_layout_shows_cohere_controls_only_for_cohere():
    by_key = {item["key"]: item for item in catalog()}
    cohere_values = {"asr_backend": "cohere_transcribe_2"}
    other_values = {"asr_backend": "anime_whisper"}
    for key in (
        "asr_cohere_transcript_mode",
        "asr_cohere_dtype",
        "asr_cohere_chunk_seconds",
        "asr_cohere_timeout_seconds",
        "asr_batch_size",
        "pause_split_seconds",
        "max_sentence_seconds",
    ):
        assert visible(by_key[key], cohere_values)
    for key in (
        "asr_cohere_transcript_mode",
        "asr_cohere_dtype",
        "asr_cohere_chunk_seconds",
        "asr_cohere_timeout_seconds",
    ):
        assert not visible(by_key[key], other_values)


def test_transcribe_cohere_runner_maps_tokens_and_restores_punctuation(tmp_path, monkeypatch):
    audio_path = tmp_path / "sample.wav"
    sf.write(audio_path, np.full(16000 * 3, 0.1, dtype=np.float32), 16000)

    fake_python = tmp_path / "python.exe"
    fake_python.write_text("", encoding="utf-8")
    fake_model_dir = tmp_path / "model"
    fake_model_dir.mkdir()
    monkeypatch.setattr(cohere_transcribe, "runtime_python", lambda: fake_python)
    monkeypatch.setattr(cohere_transcribe, "runtime_root", lambda: tmp_path)
    monkeypatch.setattr(cohere_transcribe, "model_directory", lambda: fake_model_dir)
    monkeypatch.setattr(cohere_transcribe, "complete_model", lambda verify=False: True)
    monkeypatch.setattr(asr_cohere_runner, "_can_use_asmr_vad", lambda: False)
    monkeypatch.setattr(asr, "portable_home", lambda: tmp_path)

    class FakeProcess:
        returncode = 0

        def __init__(self, cmd, **kwargs):
            out_idx = cmd.index("--output") + 1
            req_idx = cmd.index("--request") + 1
            req = json.loads(Path(cmd[req_idx]).read_text(encoding="utf-8"))
            clip = req["clips"][0]
            payload = {
                "language": req["language"],
                "clips": [
                    {
                        "index": 0,
                        "start": clip["start"],
                        "end": clip["end"],
                        "text": "柔らかい感触。",
                        "tokens": [
                            {"text": "柔", "start": 0.2, "end": 0.5},
                            {"text": "ら", "start": 0.5, "end": 0.7},
                            {"text": "か", "start": 0.7, "end": 0.9},
                            {"text": "い", "start": 0.9, "end": 1.1},
                            {"text": "感", "start": 1.1, "end": 1.4},
                            {"text": "触", "start": 1.4, "end": 1.8},
                        ],
                    }
                ],
            }
            Path(cmd[out_idx]).write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )

        def poll(self):
            return 0

        def terminate(self):
            pass

        def kill(self):
            pass

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(asr.subprocess, "Popen", FakeProcess)
    settings = ProjectSettings(
        asr_backend="cohere_transcribe_2", asr_model=cohere_transcribe.MODEL_ID
    )
    sentences, language = asr.transcribe_source(audio_path, settings, source_language="ja")
    assert language == "ja"
    assert len(sentences) == 1
    assert sentences[0].source_text == "柔らかい感触。"
    assert sentences[0].start_seconds == pytest.approx(0.2, abs=0.05)
    assert sentences[0].end_seconds == pytest.approx(1.8, abs=0.05)


def test_transcribe_cohere_rejects_unverified_custom_model(tmp_path, monkeypatch):
    audio_path = tmp_path / "sample.wav"
    sf.write(audio_path, np.full(16000, 0.1, dtype=np.float32), 16000)
    fake_python = tmp_path / "python.exe"
    fake_python.write_text("", encoding="utf-8")
    monkeypatch.setattr(cohere_transcribe, "runtime_python", lambda: fake_python)
    settings = ProjectSettings(asr_backend="cohere_transcribe_2", asr_model="other/custom-model")
    with pytest.raises(AsmrDubberError, match="内置固定快照"):
        asr.transcribe_source(audio_path, settings, source_language="ja")
