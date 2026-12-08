"""Pinned Cohere Transcribe 2.0 assets and an isolated Transformers 5 runtime.

Downloads check the ModelScope mirror first and fall back to Hugging Face / GitHub
archives, verifying exact byte size and SHA-256 before atomic publication.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

import httpx

from .errors import AsmrDubberError, InstallPausedError
from .mirrors import load_mirror_config
from .platforms import portable_home, virtualenv_executable

MODEL_ID = "CohereLabs/cohere-transcribe-2.0"


def manifest() -> dict:
    return json.loads(
        Path(__file__).with_name("cohere_manifest.json").read_text(encoding="utf-8")
    )


def runtime_root() -> Path:
    return portable_home() / "runtimes" / "cohere-transcribe-2"


def runtime_python() -> Path:
    return virtualenv_executable(runtime_root() / ".venv", "python")


def model_directory() -> Path:
    return portable_home() / "models" / "cohere-transcribe-2" / manifest()["revision"]


def file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def complete_model(*, verify: bool = False) -> bool:
    root = model_directory()
    for name, record in manifest()["files"].items():
        path = root / name
        if not path.is_file() or path.stat().st_size != record["size"]:
            return False
        if verify and file_digest(path) != record["sha256"]:
            return False
    return True


def download_urls(name: str) -> list[str]:
    revision = manifest()["revision"]
    config = load_mirror_config()
    base = config["modelscope"]["base_url"].rstrip("/")
    upstream = f"https://huggingface.co/{MODEL_ID}/resolve/{revision}/{name}"
    return [f"{base}/artifacts/models/cohere-transcribe-2/{revision}/{name}", upstream]


def transformers_wheel_urls() -> list[str]:
    info = manifest()["transformers_wheel"]
    config = load_mirror_config()
    base = config["modelscope"]["base_url"].rstrip("/")
    return [f"{base}/{info['path']}"]


def _download_verified_file(
    path: Path,
    *,
    label: str,
    expected_size: int,
    expected_sha256: str,
    urls: list[str],
    log: Callable,
    cancelled: Callable,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if (
        path.is_file()
        and path.stat().st_size == expected_size
        and file_digest(path) == expected_sha256
    ):
        return path
    partial = path.with_name(path.name + ".partial")
    errors = []
    with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(120, connect=30)) as client:
        for url in urls:
            for _attempt in range(2):
                if cancelled():
                    raise InstallPausedError("Cohere Transcribe 2.0 下载已暂停，再次下载可继续。")
                provider = "ModelScope" if "modelscope" in url else "Upstream"
                log(f"Cohere Transcribe 2.0 下载 {label}：{provider}")
                try:
                    offset = partial.stat().st_size if partial.exists() else 0
                    if offset >= expected_size:
                        if offset == expected_size and file_digest(partial) == expected_sha256:
                            os.replace(partial, path)
                            return path
                        partial.unlink()
                        offset = 0
                    with client.stream("GET", url, headers={"Range": f"bytes={offset}-"}) as resp:
                        resp.raise_for_status()
                        resumed = resp.status_code == 206 and offset > 0
                        if resp.status_code == 206:
                            start = offset if resumed else 0
                            if not resp.headers.get("content-range", "").startswith(
                                f"bytes {start}-"
                            ):
                                raise ValueError("下载服务器返回了错误的续传范围")
                        size = offset if resumed else 0
                        last_report = time.monotonic()
                        with partial.open("ab" if resumed else "wb") as handle:
                            for chunk in resp.iter_bytes(1024 * 1024):
                                if cancelled():
                                    raise InstallPausedError(
                                        "Cohere Transcribe 2.0 下载已暂停，再次下载可继续。"
                                    )
                                size += len(chunk)
                                if size > expected_size:
                                    raise ValueError("下载文件超过固定清单的大小")
                                handle.write(chunk)
                                if time.monotonic() - last_report > 2:
                                    log(
                                        f"Cohere Transcribe 2.0 下载 {label} "
                                        f"{100 * size / expected_size:.1f}%"
                                    )
                                    last_report = time.monotonic()
                    if (
                        partial.stat().st_size != expected_size
                        or file_digest(partial) != expected_sha256
                    ):
                        partial.unlink()
                        raise ValueError("模型文件大小或 SHA-256 不匹配")
                    os.replace(partial, path)
                    return path
                except (httpx.HTTPError, OSError, ValueError) as exc:
                    errors.append(f"{url}: {type(exc).__name__}: {exc}")
    raise AsmrDubberError("Cohere Transcribe 2.0 所有下载源均失败：" + "；".join(errors))


def download_model(*, log: Callable = print, cancelled: Callable = lambda: False) -> Path:
    """Resume interrupted files, check every hash, and publish by atomic rename."""
    root = model_directory()
    root.mkdir(parents=True, exist_ok=True)
    for name, record in manifest()["files"].items():
        if cancelled():
            raise InstallPausedError("Cohere Transcribe 2.0 下载已暂停，再次下载可继续。")
        _download_verified_file(
            root / name,
            label=name,
            expected_size=record["size"],
            expected_sha256=record["sha256"],
            urls=download_urls(name),
            log=log,
            cancelled=cancelled,
        )
    return root


def _prepare_transformers_package(*, log: Callable, cancelled: Callable) -> str:
    data = manifest()
    wheel = data["transformers_wheel"]
    target = runtime_root() / "wheels" / wheel["filename"]
    try:
        _download_verified_file(
            target,
            label=wheel["filename"],
            expected_size=wheel["size"],
            expected_sha256=wheel["sha256"],
            urls=transformers_wheel_urls(),
            log=log,
            cancelled=cancelled,
        )
        return str(target)
    except AsmrDubberError:
        revision = data["transformers_revision"]
        log("ModelScope 暂未找到 Transformers wheel，回退到 GitHub 源码归档安装")
        return f"https://github.com/huggingface/transformers/archive/{revision}.zip"


def install_runtime(
    uv: Path, run: Callable, *, env: dict, log: Callable, cancelled: Callable
) -> str:
    root = runtime_root()
    root.mkdir(parents=True, exist_ok=True)
    transformers_spec = _prepare_transformers_package(log=log, cancelled=cancelled)
    commands = []
    if not runtime_python().is_file():
        commands.append([str(uv), "venv", str(root / ".venv"), "--python", sys.executable])
    commands.append(
        [
            str(uv),
            "pip",
            "install",
            "--python",
            str(runtime_python()),
            "--torch-backend",
            "auto",
            "--index-strategy",
            "unsafe-best-match",
            "--index",
            "https://pypi.tuna.tsinghua.edu.cn/simple",
            "--default-index",
            "https://pypi.org/simple",
            "torch==2.11.0",
            "torchaudio==2.11.0",
            transformers_spec,
            "accelerate>=1.10,<2",
            "numpy==2.3.5",
            "soundfile>=0.13,<1",
            "soxr>=0.5,<1",
            "librosa>=0.11,<2",
            "sentencepiece>=0.2,<1",
            "protobuf>=5,<8",
        ]
    )
    for command in commands:
        result = run(command, env=env)
        if result.returncode:
            raise AsmrDubberError(
                "Cohere Transcribe 2.0 独立环境安装失败：\n" + result.stdout[-4000:]
            )
    check = run(
        [
            str(runtime_python()),
            "-c",
            (
                "import torch,torchaudio,transformers,soundfile,soxr; "
                "from transformers.models.cohere_asr_v2 import "
                "CohereAsrV2ForConditionalGeneration; "
                "print(torch.__version__, transformers.__version__)"
            ),
        ],
        env=env,
    )
    if check.returncode:
        raise AsmrDubberError(
            "Cohere Transcribe 2.0 运行依赖检测失败：\n" + check.stdout[-4000:]
        )
    download_model(log=log, cancelled=cancelled)
    data = manifest()
    (root / "ready.json").write_text(
        json.dumps(
            {
                "revision": data["revision"],
                "transformers_revision": data["transformers_revision"],
            }
        ),
        encoding="utf-8",
    )
    return "Cohere Transcribe 2.0 独立运行环境与固定模型快照已安装。"
