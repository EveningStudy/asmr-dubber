"""Built-in offline translation, and how the program treats servers on this computer."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import httpx
import pytest

from asmr_dubber import local_translation
from asmr_dubber.errors import TranslationError
from asmr_dubber.models import Sentence
from asmr_dubber.translation import translate_sentences


def _line(number: int, source: str) -> Sentence:
    return Sentence(
        id=f"s{number:06d}",
        start_seconds=number * 2.0,
        end_seconds=number * 2.0 + 1.5,
        source_text=source,
    )


def _answer(content: str) -> httpx.Response:
    return httpx.Response(
        200, json={"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
    )


class FakeServer:
    closed = 0

    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        self.api_key = "local-key"

    def ensure(self) -> str:
        return "http://127.0.0.1:1234/v1"

    def close(self) -> None:
        type(self).closed += 1


def test_grammar_fixes_every_line_and_keeps_words_from_being_called_a_sound() -> None:
    grammar = local_translation.reply_grammar(
        "translations",
        [("s000001", '吐いて"ね"'), ("s000002", "ねんねん"), ("s000003", "（笑い）")],
    )
    root = grammar.splitlines()[0]
    assert root.index("s000001") < root.index("s000002") < root.index("s000003")
    assert r"\"source\":\"吐いて\\\"ね\\\"\"," in root
    # Kana alone may be a noise, and so may a stage direction in brackets.
    assert re.findall(r'," (words|line) ', root + " ") == ["words", "line", "line"]


def test_offline_translation_uses_the_grammar_and_stops_its_server(monkeypatch) -> None:
    monkeypatch.setattr(local_translation, "LocalServer", FakeServer)
    monkeypatch.setattr(FakeServer, "closed", 0)
    sentences = [_line(1, "吸って"), _line(2, "んっ")]
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer local-key"
        requests.append(json.loads(request.content))
        return _answer(
            '{"translations":['
            '{"id":"s000001","source":"吸って","zh":"吸气","kind":"speech"},'
            '{"id":"s000002","source":"んっ","zh":"","kind":"sound"}]}'
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        report = translate_sentences(
            sentences, api_key="", model="m", base_url="", provider="local_llm", client=client
        )
    assert [sentence.zh_text for sentence in sentences] == ["吸气", ""]
    assert report.translated == 1 and report.skipped_ids == ["s000002"]
    assert "grammar" in requests[0] and "response_format" not in requests[0]
    assert requests[0]["max_tokens"] == local_translation.MAX_OUTPUT_TOKENS
    assert FakeServer.closed == 1


def test_a_server_that_is_not_running_is_reported_at_once() -> None:
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        raise httpx.ConnectError("refused", request=request)

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(TranslationError, match="连不上本机的翻译服务"),
    ):
        translate_sentences(
            [_line(index, "はい、どうぞ") for index in range(1, 9)],
            api_key="",
            model="m",
            base_url="http://127.0.0.1:11434/v1",
            provider="openai_compatible",
            client=client,
        )
    assert len(attempts) == 1


def test_thinking_is_switched_off_on_this_computer_and_dropped_when_refused() -> None:
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        requests.append(payload)
        if "reasoning_effort" in payload:
            return httpx.Response(400, json={"error": "unknown field"})
        return _answer('{"translations":[{"id":"s000001","zh":"好的","kind":"speech"}]}')

    def run(base_url: str) -> None:
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            translate_sentences(
                [_line(1, "はい")],
                api_key="",
                model="m",
                base_url=base_url,
                provider="openai_compatible",
                client=client,
            )

    run("http://localhost:11434/v1")
    assert requests[0]["reasoning_effort"] == "none"
    assert requests[0]["chat_template_kwargs"] == {"enable_thinking": False}
    assert not {"reasoning_effort", "chat_template_kwargs"} & requests[1].keys()
    requests.clear()
    run("https://example.com/v1")
    assert "reasoning_effort" not in requests[0]


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ASMR_DUBBER_HOME", str(tmp_path))
    return tmp_path


def _fake_download(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    fetched: list[str] = []

    def download(path: Path, *, label: str, expected_size: int, **_options) -> Path:
        fetched.append(label)
        path.parent.mkdir(parents=True, exist_ok=True)
        if label.endswith(".gguf"):
            with path.open("wb") as handle:
                handle.truncate(expected_size)
        else:
            with zipfile.ZipFile(path, "w") as bundle:
                bundle.writestr("llama-server.exe", b"")
        return path

    monkeypatch.setattr(local_translation, "_download_verified_file", download)
    monkeypatch.setattr(local_translation, "require_disk_space", lambda *_: None)
    monkeypatch.setattr(
        local_translation,
        "_RUNTIMES",
        dict.fromkeys(("windows", "linux"), ("llama.zip", 1, "0")),
    )
    monkeypatch.setattr(
        local_translation, "server_executable", lambda: _executable(local_translation)
    )
    return fetched


def _executable(module) -> Path:
    return module.runtime_root() / "llama-server.exe"


def test_install_once_and_remove_everything(home: Path, monkeypatch) -> None:
    from asmr_dubber.services import models

    fetched = _fake_download(monkeypatch)
    small = {
        name: local_translation.LocalModel(name, name, "", f"{name}.gguf", 8, "", "", "", 6)
        for name in ("one", "two")
    }
    monkeypatch.setattr(local_translation, "MODELS", small)
    for name in ("one", "one", "two"):
        local_translation.install(name, log=print, cancelled=lambda: False)
    assert fetched == ["llama.zip", "one.gguf", "two.gguf"]
    assert local_translation.installed_model_ids() == ["one", "two"]

    models.remove("one")
    assert local_translation.installed_model_ids() == ["two"]
    models.remove("two")
    # The server is useless without a model.
    assert not (home / "runtimes" / "llama-cpp").exists()


def test_a_missing_model_is_explained_before_anything_starts(home: Path) -> None:
    server = local_translation.LocalServer(local_translation.DEFAULT_MODEL)
    with pytest.raises(TranslationError, match="设置 → 模型"):
        server.ensure()
    server.close()


def test_every_model_is_pinned() -> None:
    for model in local_translation.MODELS.values():
        assert len(model.sha256) == 64 and model.size > 10**9 and model.help
        assert all(url.startswith("https://") for url in model.urls)


@pytest.mark.parametrize(
    ("provider", "warned"), [(local_translation.PROVIDER, True), ("deepseek", False)]
)
def test_a_program_that_holds_the_video_memory_is_named(monkeypatch, provider, warned) -> None:
    from types import SimpleNamespace

    from asmr_dubber.services import application

    settings = SimpleNamespace(translation_provider=provider)
    monkeypatch.setattr(
        application, "load_project", lambda _path: (SimpleNamespace(settings=settings), None)
    )
    monkeypatch.setattr(
        application, "busy_values", lambda _gb: {"program": "game.exe", "used": "7.0", "free": "2"}
    )
    monkeypatch.setattr(
        application.runtime_manager, "detect_hardware", lambda: SimpleNamespace(vram_gb=12.0)
    )
    lines: list[str] = []
    application.Application._report_busy_video_memory(
        {"kind": "translate", "project": "p"}, lines.append
    )
    assert bool(lines) is warned
    assert not warned or "game.exe" in lines[0]
