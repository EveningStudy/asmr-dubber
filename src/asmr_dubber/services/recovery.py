"""Classify local runtime and recognition failures for the recovery dialog."""

from __future__ import annotations

import os
import re

from .. import dll_dependencies as deps
from ..runtime_health import windows_status

_STATUS = {
    0xC0000135: "dll",
    0xC000007B: "incompatible",
    0xC0000139: "incompatible",
    0xC0000142: "startup",
    0xC0000005: "startup",
    0xC000001D: "unsupported",
    0xC0000017: "ram",
}
_LIBRARY = re.compile(r"[\w.+-]+\.dll\b", re.I)


def bind_recognition(request, settings):
    from .models import SEPARATION_MODELS

    request["backend"] = settings.asr_backend
    request["separation_id"] = next(
        (k for k, v in SEPARATION_MODELS.items() if v == settings.separation_model), None
    )


def open_optional_features() -> dict:
    if os.name != "nt":
        raise ValueError("仅适用于 Windows。")
    os.startfile("ms-settings:optionalfeatures")
    return {"ok": True}


def dll_issues(names: list[str]) -> list[str]:
    issues = {
        "bundled"
        if name.lower().startswith(("ggml", "crispasr", "whisper."))
        else deps.dll_kind(name)
        for name in names
    }
    return [key for key in ("vc", "media", "driver", "bundled", "other_dll") if key in issues]


def technical_detail(message: str) -> str:
    """Keep the diagnostic and any installer output, omit the CLI navigation steps."""
    if deps.PARAKEET_CHECK not in message:
        return message
    return "\n".join(
        line
        for line in message.splitlines()
        if line
        not in {
            deps.PARAKEET_CHECK,
            deps.ADVICE_MEDIA,
            deps.ADVICE_NVIDIA,
            deps.ADVICE_CUDA,
            deps.ADVICE_VC,
            deps.ADVICE_OTHER,
        }
    )


def classify(message: str, code: str = "") -> list[str]:
    """Use missing imports, never the inventory of present or optional DLLs."""
    names = []
    for line in message.splitlines():
        if line.startswith(("Parakeet 缺少运行所需的 DLL：", "- 缺少 ")):
            names.extend(_LIBRARY.findall(line.split("（", 1)[0]))
    if names:
        return dll_issues(names)
    text = message.partition("\n诊断（")[0].casefold()
    if status := windows_status(text):
        return [_STATUS.get(status, "startup")]
    if code in {"API_KEY_INVALID", "API_KEY_MISSING"}:
        return ["key"]
    if code == "MEDIA_UNREADABLE" or "文件可能已损坏" in text:
        return ["audio"]
    if any(s in text for s in ("磁盘空间不足", "no space left", "winerror 112", "errno 28")):
        return ["disk"]
    if any(s in text for s in ("winerror 5]", "permission denied", "拒绝访问", "winerror 32]")):
        return ["access"]
    if "winerror 206" in text or "路径过长" in text:
        return ["path"]
    if any(s in text for s in ("winerror 1455", "页面文件太小", "内存不足")):
        return ["ram"]
    if any(s in text for s in ("cuda out of memory", "显存不足", "cudaerroroutofmemory")):
        return ["vram"]
    if "out of memory" in text or "memoryerror" in text:
        return ["ram"]
    if any(s in text for s in ("cuda driver version is insufficient", "no nvidia driver")):
        return ["driver"]
    if any(s in text for s in ("no kernel image", "不支持的指令", "未检测到 nvidia gpu")):
        return ["unsupported"]
    if "cuda error" in text:
        return ["cuda"]
    if "数字静音" in text or "没有有效信号" in text:
        return ["silent"]
    if any(s in text for s in ("未检测到可识别", "没有检测到语音", "未识别到带有效时间戳的语音")):
        return ["speech"]
    if "仅支持日语" in text or "不支持该源语言" in text or "英语/中文识别可使用" in text:
        return ["language"]
    if "超时" in text or "timed out" in text or "没有任何响应" in text:
        return ["timeout"]
    if "winerror 193" in text or "winerror 127" in text:
        return ["incompatible"]
    if code.startswith("DLL_") or any(s in text for s in ("winerror 126", "dll load failed")):
        return ["dll"]
    if any(
        s in text
        for s in ("分离模型还没有下载", "分离文件缺失", "分离模型未校验", "分离环境未安装")
    ):
        return ["separation"]
    if code == "RUNTIME_MISSING" or any(
        s in text
        for s in ("未安装", "模型缺失", "请先安装", "请先在模型页安装", "未下载", "还没有下载")
    ):
        return ["missing"]
    if "no module named" in text or "modulenotfounderror" in text:
        return ["module"]
    if any(s in text for s in ("网络", "connection error", "connection refused", "请求失败")):
        return ["network"]
    return ["unknown"]


def failure_issues(task: dict, message: str, code: str) -> list[str]:
    request = task["request"]
    kind = request["kind"]
    if kind == "auto":
        kind = task.get("plans", {}).get(request.get("project"), {}).get("stage")
    if kind in {"download", "repair"}:
        issues = classify(message, code)
        if code.startswith("DLL_") or issues[0] in {"disk", "access", "unsupported", "path"}:
            return issues
        if kind == "download" and issues[0] in {"network", "timeout"}:
            return ["install_failed"]
        return []
    if kind != "analyze":
        return []
    if code in {"PROJECT_CONFLICT", "PROJECT_INVALID"}:
        return []
    return classify(message, code)


def report_result(message: str) -> dict:
    # Repair logs precede the final check. Never use an earlier probe as the verdict.
    report = message.rsplit("\n\n修复后复检：\n", 1)[-1]
    verdict = re.search(r"^(通过|未通过|未安装)：", report, re.M)
    passed = bool(verdict and verdict.group(1) == "通过" and "\n- 缺少 " not in report)
    issues = [] if passed else classify(report)
    if issues == ["dll"]:
        issues = ["unresolved"]
    elif issues == ["unknown"]:
        issues = ["failed"]
    if "需要手动重启 Windows" in message:
        issues = ["restart"]
    if "运行库修复未完成" in message or "缺少便携修复脚本" in message:
        issues = ["vc_failed"]
    return {"message": message, "issues": issues, "passed": passed and not issues}
