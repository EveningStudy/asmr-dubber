"""Built-in offline translation: a pinned llama.cpp server running one downloaded model.

The server listens on this computer only, is started for a translation and stopped when
that translation ends, so the video memory is free again for recognition and dubbing.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import re
import secrets
import shutil
import socket
import subprocess
import tarfile
import threading
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

from .cohere_transcribe import _download_verified_file
from .errors import EnvironmentError
from .mirrors import load_mirror_config
from .platforms import current_platform, portable_home
from .storage import require_disk_space
from .task_control import register_process, terminate_process_tree, unregister_process
from .translation_schema import _NonRetryableTranslationError

logger = logging.getLogger(__name__)

PROVIDER = "local_llm"
LABEL = "本地翻译"
CONTEXT_TOKENS = 16_384
MAX_OUTPUT_TOKENS = 4_096
START_TIMEOUT_SECONDS = 300.0

LLAMA_BUILD = "b13666"
# The Vulkan build runs on NVIDIA, AMD and Intel cards and falls back to the processor.
_RUNTIMES = {
    "windows": (
        f"llama-{LLAMA_BUILD}-bin-win-vulkan-x64.zip",
        31_157_500,
        "7a1719b223d23683241495c5af190db70bef311d61246f8b2c1f7e05f25b38ee",
    ),
    "linux": (
        f"llama-{LLAMA_BUILD}-bin-ubuntu-vulkan-x64.tar.gz",
        29_495_082,
        "ba2c43e41c0919a48eabd8b52e84ccbfdb0f6efe2a7244bda833dea9fb40ae7e",
    ),
}


@dataclass(frozen=True)
class LocalModel:
    id: str
    label: str
    help: str
    filename: str
    size: int
    sha256: str
    modelscope: str
    huggingface: str
    vram_gb: float

    @property
    def path(self) -> Path:
        return portable_home() / "models" / "local-translation" / self.filename

    @property
    def urls(self) -> list[str]:
        sources = []
        if self.modelscope:
            sources.append(
                f"https://www.modelscope.cn/models/{self.modelscope}/resolve/master/{self.filename}"
            )
        sources.append(f"https://huggingface.co/{self.huggingface}/resolve/main/{self.filename}")
        return sources


MODELS: dict[str, LocalModel] = {
    model.id: model
    for model in (
        # Chosen by reading 152 real lines blind against Hy-MT3 7B and two fine-tunes for ASMR:
        # the fewest skipped lines and mistranslations.  Models of 30B and up need about
        # 20 GB of memory next to everything else and were too slow to use on 12 GB cards.
        LocalModel(
            id="index-translate-9b",
            label="Index-Translate 9B",
            help="译文自然，很少漏句；支持日、英、中互译",
            filename="Index-Translate-9B.Q4_K_M.gguf",
            size=5_780_090_304,
            sha256="9cc6758b0007f4cbf42ea3400768cbff91ae74ef8d640e467158348426d33713",
            modelscope="IndexTeam/Index-Translate-9B-GGUF",
            huggingface="IndexTeam/Index-Translate-9B-GGUF",
            vram_gb=7,
        ),
    )
}
DEFAULT_MODEL = next(iter(MODELS))


def runtime_root() -> Path:
    return portable_home() / "runtimes" / "llama-cpp" / LLAMA_BUILD


def server_executable() -> Path:
    name = "llama-server.exe" if current_platform().is_windows else "llama-server"
    root = runtime_root()
    # The Linux archive has one folder at the top.
    return next(iter(sorted(root.glob(f"*/{name}"))), root / name)


def model_installed(model: LocalModel) -> bool:
    return model.path.is_file() and model.path.stat().st_size == model.size


def installed_model_ids() -> list[str]:
    if not server_executable().is_file():
        return []
    return [model.id for model in MODELS.values() if model_installed(model)]


def install(model_id: str, *, log: Callable, cancelled: Callable) -> str:
    """Download the server and one model, resuming what is already there."""

    model = MODELS[model_id]
    _install_runtime(log=log, cancelled=cancelled)
    if not model_installed(model):
        model.path.parent.mkdir(parents=True, exist_ok=True)
        partial = model.path.with_name(model.path.name + ".partial")
        present = partial.stat().st_size if partial.is_file() else 0
        require_disk_space(model.path.parent, max(0, model.size - present))
        _download_verified_file(
            model.path,
            label=model.filename,
            expected_size=model.size,
            expected_sha256=model.sha256,
            urls=model.urls,
            log=log,
            cancelled=cancelled,
            product=LABEL,
        )
    return f"{LABEL} {model.label} 已安装。"


def _install_runtime(*, log: Callable, cancelled: Callable) -> None:
    if server_executable().is_file():
        return
    platform = current_platform()
    if platform.id not in _RUNTIMES or platform.architecture.casefold() not in {"amd64", "x86_64"}:
        raise EnvironmentError(f"{LABEL}目前只支持 64 位 Windows 和 Linux（x86）。")
    filename, size, digest = _RUNTIMES[platform.id]
    root = runtime_root()
    archive = root.parent / filename
    mirror = load_mirror_config()["modelscope"]["base_url"].rstrip("/")
    _download_verified_file(
        archive,
        label=filename,
        expected_size=size,
        expected_sha256=digest,
        urls=[
            f"{mirror}/artifacts/runtimes/llama.cpp/{LLAMA_BUILD}/{filename}",
            f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_BUILD}/{filename}",
        ],
        log=log,
        cancelled=cancelled,
        product=LABEL,
    )
    staging = root.with_name(f".{LLAMA_BUILD}.staging")
    shutil.rmtree(staging, ignore_errors=True)
    if filename.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(staging)
    else:
        with tarfile.open(archive) as bundle:
            bundle.extractall(staging, filter="data")
    shutil.rmtree(root, ignore_errors=True)
    staging.replace(root)
    archive.unlink(missing_ok=True)
    if not server_executable().is_file():
        raise EnvironmentError(f"{LABEL}的运行程序不完整，请重新下载。")


def removable_paths(model_id: str) -> list[Path]:
    """Files to delete for one model; the server goes with the last of them."""

    model = MODELS[model_id]
    others = any(model_installed(other) for other in MODELS.values() if other.id != model_id)
    paths = [model.path, model.path.with_name(model.path.name + ".partial")]
    return paths if others else [*paths, runtime_root().parent]


# What one line of each kind of reply may look like.  The text comes before ``kind``:
# asked for the kind first, small models call "breathe in" a breathing sound and skip it.
_TRANSLATED_LINE = (
    r'"\"zh\":\"" (ch+ "\",\"kind\":\"" ("speech" | "sound")'
    r' | "\",\"kind\":\"sound") "\"}"'
    "\n"
    r'words ::= "\"zh\":\"" ch+ "\",\"kind\":\"speech\"}"'
)
_LINE_RULES = {
    "translations": _TRANSLATED_LINE,
    "revisions": _TRANSLATED_LINE,
    "corrections": (
        r'"\"script_quotes\":[" (quote ("," quote)*)? "],\"text\":\"" ch* "\"}"'
        "\n"
        r'quote ::= "{\"id\":\"p" [0-9]+ "\",\"quote\":\"" ch+'
        r' "\",\"skip_before\":\"" ch* "\"}"'
    ),
}


_STAGE_DIRECTION = re.compile(r"[（(\[【].*?[)）\]】]")
_KANJI = re.compile(r"[\u4e00-\u9fff]")


def _has_words(source: str) -> bool:
    """Japanese writes moans, breaths and rubbing noises in kana; kanji means words."""

    return bool(_KANJI.search(_STAGE_DIRECTION.sub("", source)))


def reply_grammar(kind: str, lines: list[tuple[str, str]]) -> str:
    """A llama.cpp grammar for one reply: every id once, in order, in the expected JSON.

    With plain JSON mode small models close the object after the first line.  Repeating
    the source before each translation keeps them from sliding one line off, which makes
    "breathe in" and "breathe out" swap places.  A line with real words cannot be passed
    off as a sound either; small models do that to about one line in ten.
    """

    def item(identifier: str, source: str) -> str:
        head = f'{{"id":{json.dumps(identifier)},'
        if kind != "corrections":
            head += f'"source":{json.dumps(source, ensure_ascii=False)},'
        rule = "words" if kind != "corrections" and _has_words(source) else "line"
        # JSON's string escapes are also the escapes of a grammar literal.
        return f"{json.dumps(head, ensure_ascii=False)} {rule}"

    items = ' "," '.join(item(*line) for line in lines)
    return "\n".join(
        (
            f'root ::= "{{\\"{kind}\\":[" {items} "]}}"',
            f"line ::= {_LINE_RULES[kind]}",
            r"""ch ::= [^"\\\x00-\x1f] | "\\" ["\\]""",
        )
    )


def without_source(kind: str, content: str) -> str:
    """Drop the repeated source lines; the rest of the program does not expect them."""

    try:
        reply = json.loads(content)
        for item in reply[kind]:
            item.pop("source", None)
    except (ValueError, KeyError, TypeError, AttributeError):
        return content  # cut off by the output limit; the caller reports that
    return json.dumps(reply, ensure_ascii=False)


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class LocalServer:
    """One llama.cpp server, started on first use and stopped by ``close``."""

    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        self.api_key = secrets.token_urlsafe(24)
        self.base_url = ""
        self._process: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()
        self._closed = False

    def ensure(self) -> str:
        """Start the server when it is not running; returns its address."""

        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return self.base_url
            if self._closed:
                raise _NonRetryableTranslationError(f"{LABEL}已停止。", fatal=True)
            self._start()
            return self.base_url

    def _start(self) -> None:
        model = MODELS.get(self.model_id)
        if model is None:
            raise _NonRetryableTranslationError(f"{LABEL}没有这个模型：{self.model_id}", fatal=True)
        if model.id not in installed_model_ids():
            raise _NonRetryableTranslationError(
                f"{LABEL}模型还没有下载，请到“设置 → 模型”里下载。", fatal=True
            )
        _make_room(model.vram_gb + 1.0)
        port = _free_port()
        log_path = portable_home() / "logs" / "local-translation.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            str(server_executable()),
            *("--model", str(model.path)),
            *("--host", "127.0.0.1", "--port", str(port)),
            *("--ctx-size", str(CONTEXT_TOKENS), "--parallel", "1"),
            # Thinking would spend minutes on every batch before the first line.
            *("--jinja", "--reasoning", "off", "--no-webui"),
            # Drafts the repeated source lines from the prompt.
            *("--spec-type", "ngram-simple", "--spec-ngram-simple-size-n", "6"),
            *("--spec-ngram-simple-size-m", "16"),
        ]
        started = time.monotonic()
        with log_path.open("wb") as output:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                cwd=server_executable().parent,
                env={**os.environ, "LLAMA_API_KEY": self.api_key},
                start_new_session=os.name != "nt",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        self._process = process
        atexit.register(self.close)
        register_process(process)
        address = f"http://127.0.0.1:{port}"
        while True:
            if process.poll() is not None:
                raise _NonRetryableTranslationError(
                    f"{LABEL}模型启动失败，可能是内存或显存不够。详细记录：{log_path}", fatal=True
                )
            try:
                if httpx.get(f"{address}/health", timeout=2.0, trust_env=False).is_success:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() - started > START_TIMEOUT_SECONDS:
                self._stop()
                raise _NonRetryableTranslationError(f"{LABEL}模型加载超时。", fatal=True)
            time.sleep(0.2)
        self.base_url = f"{address}/v1"
        logger.info("%s已启动：%s，用时 %.1f 秒", LABEL, model.label, time.monotonic() - started)

    def _stop(self) -> None:
        process, self._process = self._process, None
        if process is not None:
            unregister_process(process)
            terminate_process_tree(process)

    def close(self) -> None:
        # Also called from the thread that cancels a task while ``ensure`` still waits,
        # so stop the process first instead of waiting for the lock.
        self._closed = True
        self._stop()
        atexit.unregister(self.close)


def _make_room(needed_gb: float) -> None:
    """Unload the recognition and dubbing models that a batch keeps in video memory."""

    from .asr import evict_recognition_session_if_low_vram
    from .tts_daemon import evict_tts_daemons

    evict_tts_daemons()
    evict_recognition_session_if_low_vram(min_free_gb=needed_gb)
