import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

from asmr_dubber import dll_dependencies as deps
from asmr_dubber import runtime_health as health


def _fake_pe(path: Path, imports: list[str]) -> None:
    """Smallest PE32+ file whose import table names ``imports``."""

    header, optional_size, raw, rva = 0x40, 240, 0x200, 0x1000
    names = bytearray()
    offsets = []
    descriptors_size = 20 * (len(imports) + 1)
    for name in imports:
        offsets.append(descriptors_size + len(names))
        names += name.encode() + b"\0"
    section = bytearray()
    for offset in offsets:
        section += struct.pack("<IIIII", 0, 0, 0, rva + offset, 0)
    section += b"\0" * 20 + names
    data = bytearray(raw + len(section))
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, header)
    data[header : header + 4] = b"PE\0\0"
    struct.pack_into("<H", data, header + 6, 1)
    struct.pack_into("<H", data, header + 20, optional_size)
    optional = header + 24
    struct.pack_into("<H", data, optional, 0x20B)
    struct.pack_into("<I", data, optional + 112 + 8, rva)
    table = optional + optional_size
    struct.pack_into("<II", data, table + 8, len(section), rva)
    struct.pack_into("<I", data, table + 20, raw)
    data[raw:] = section
    path.write_bytes(bytes(data))


def _windows(tmp_path: Path, monkeypatch, present: list[str]) -> None:
    system = tmp_path / "Windows" / "System32"
    system.mkdir(parents=True)
    for name in present:
        (system / name).write_bytes(b"")
    monkeypatch.setenv("SYSTEMROOT", str(tmp_path / "Windows"))
    monkeypatch.setenv("PATH", "")


def test_missing_dll_is_named_with_the_file_that_needs_it(tmp_path, monkeypatch):
    _windows(tmp_path, monkeypatch, ["KERNEL32.dll"])
    bundle = tmp_path / "bin"
    bundle.mkdir()
    _fake_pe(
        bundle / "tool.exe",
        ["helper.dll", "VCRUNTIME140.dll", "KERNEL32.dll", "api-ms-win-crt-runtime-l1-1-0.dll"],
    )
    _fake_pe(bundle / "helper.dll", ["MFPlat.DLL", "python311.dll", "KERNEL32.dll"])

    missing = deps.missing_dlls([bundle / "tool.exe"], [bundle])

    assert missing == {"VCRUNTIME140.dll": ["tool.exe"], "MFPlat.DLL": ["helper.dll"]}
    report = "\n".join(deps.describe_missing(missing))
    assert "缺少 MFPlat.DLL（helper.dll 需要）" in report
    assert deps.ADVICE_MEDIA in report and deps.ADVICE_VC in report


def test_nothing_missing_is_said_plainly(tmp_path, monkeypatch):
    _windows(tmp_path, monkeypatch, ["KERNEL32.dll", "nvcuda.dll"])
    _fake_pe(tmp_path / "tool.exe", ["KERNEL32.dll", "nvcuda.dll"])
    assert deps.describe_missing(deps.missing_dlls([tmp_path / "tool.exe"])) == [
        "DLL 依赖检查：所需 DLL 都能找到。"
    ]


def test_unreadable_files_are_not_guessed_about(tmp_path):
    (tmp_path / "broken.dll").write_bytes(b"not a program")
    (tmp_path / "empty.dll").write_bytes(b"")
    assert deps.pe_imports(tmp_path / "broken.dll") == []
    assert deps.pe_imports(tmp_path / "empty.dll") == []


def test_advice_matches_the_kind_of_dll():
    assert deps.advice_for("vcomp140.dll") == deps.ADVICE_VC
    assert deps.advice_for("MFReadWrite.dll") == deps.ADVICE_MEDIA
    assert deps.advice_for("nvcuda.dll") == deps.ADVICE_NVIDIA
    assert deps.advice_for("cudnn_ops64_9.dll") == deps.ADVICE_CUDA
    assert deps.advice_for("ggml-base.dll") == deps.ADVICE_OTHER


def test_python_backend_failure_scans_the_dll_named_in_the_error(tmp_path, monkeypatch):
    _windows(tmp_path, monkeypatch, ["KERNEL32.dll"])
    lib = tmp_path / "site-packages" / "torch" / "lib"
    lib.mkdir(parents=True)
    _fake_pe(lib / "c10.dll", ["KERNEL32.dll", "VCOMP140.DLL"])
    message = (
        "未通过：退出码 1\nOSError: [WinError 126] 找不到指定的模块。 "
        f'Error loading "{lib / "c10.dll"}" or one of its dependencies.'
    )
    if lib.drive:  # the error text carries a Windows path only on Windows
        report = "\n".join(health._dependency_report("indextts2", message))
        assert "缺少 VCOMP140.DLL（c10.dll 需要）" in report
    assert health._dependency_report("indextts2", "通过：启动/依赖导入成功") == []


def test_parakeet_report_reads_the_installed_crispasr(tmp_path, monkeypatch):
    _windows(tmp_path, monkeypatch, ["KERNEL32.dll"])
    home = tmp_path / "home"
    bundle = home / "runtimes" / "crispasr" / "bin"
    bundle.mkdir(parents=True)
    _fake_pe(bundle / "crispasr.exe", ["crispasr.dll", "KERNEL32.dll"])
    _fake_pe(bundle / "crispasr.dll", ["MFReadWrite.dll"])
    monkeypatch.setattr(health, "portable_home", lambda: home)
    report = "\n".join(health._dependency_report("parakeet_nemo", "通过"))
    assert "缺少 MFReadWrite.dll（crispasr.dll 需要）" in report
    monkeypatch.setattr(health, "portable_home", lambda: tmp_path / "nowhere")
    assert health._dependency_report("parakeet_nemo", "未通过") == []


def test_parakeet_missing_media_stops_before_audio_and_reinstall(tmp_path, monkeypatch):
    from asmr_dubber import asr, pipeline, runtime_manager
    from asmr_dubber.errors import MissingDllError, classify_error
    from asmr_dubber.model_registry import ASR_BACKENDS
    from asmr_dubber.models import ProjectSettings
    from asmr_dubber.services.batch_preflight import FAIL, check_models

    _windows(tmp_path, monkeypatch, ["KERNEL32.dll"])
    platform = SimpleNamespace(is_windows=True, id="windows")
    for module in (asr, runtime_manager, health):
        monkeypatch.setattr(module, "portable_home", lambda: tmp_path)
    for module in (asr, runtime_manager):
        monkeypatch.setattr(module, "current_platform", lambda: platform)
    binary = asr._crispasr_executable()
    binary.parent.mkdir(parents=True)
    _fake_pe(binary, ["MFPlat.DLL", "MFReadWrite.dll", "KERNEL32.dll"])
    spec = ASR_BACKENDS["parakeet_nemo"]
    for model in spec.models:
        path = asr._parakeet_model_path(model)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.touch()
        assert runtime_manager.backend_model_status(spec, model).state == "blocked"
    status = runtime_manager.backend_status(spec)
    assert status.state == "blocked" and status.detail.count("媒体功能包") == 1
    settings = ProjectSettings(asr_backend=spec.id, asr_model=spec.models[0])
    plan = SimpleNamespace(sources=[SimpleNamespace()], subtitles_only=True)
    check = check_models([plan], settings)[0]
    assert check.status == FAIL and check.message == status.detail
    with pytest.raises(MissingDllError) as error:
        asr._transcribe_parakeet(tmp_path / "no-audio.wav", settings, None)
    assert "MFPlat.DLL" in str(error.value) and "设置 → 日志" in str(error.value)
    assert classify_error(error.value) == ("DLL_MISSING", "")
    project = SimpleNamespace(source_language="ja", settings=settings, sentences=[])
    with pytest.raises(MissingDllError):
        pipeline._analyze_project_impl(project, tmp_path)
    project.sentences.append(object())
    pipeline._analyze_project_impl(project, tmp_path)  # Reusing the transcript needs no DLL.
    assert not (tmp_path / "temp").exists()
    monkeypatch.setattr(
        "asmr_dubber.user_settings.load_user_settings",
        lambda: SimpleNamespace(pypi_index_url="", huggingface_endpoint=""),
    )
    monkeypatch.setattr(
        runtime_manager, "import_backend_model_packs", lambda *a, **k: pytest.fail("download")
    )
    for force in (False, True):
        with pytest.raises(MissingDllError, match="媒体功能包"):
            runtime_manager.install_backend(spec.id, force=force)
    if health.os.name == "nt":
        monkeypatch.setattr(health, "_probe", lambda *a, **k: pytest.fail("launch"))
        assert "缺少 MFPlat.DLL" in health.check_runtime_health(spec.id)
    for dll in ("MFPlat.DLL", "MFReadWrite.dll"):
        (tmp_path / "Windows" / "System32" / dll).touch()
    assert runtime_manager.backend_status(spec).state == "ready"


def test_new_pack_with_missing_vc_cannot_report_ready(tmp_path, monkeypatch):
    from asmr_dubber import runtime_manager
    from asmr_dubber.errors import MissingDllError
    from asmr_dubber.user_settings import UserSettings

    _windows(tmp_path, monkeypatch, [])
    monkeypatch.setattr(runtime_manager, "portable_home", lambda: tmp_path)
    monkeypatch.setattr(
        runtime_manager, "current_platform", lambda: SimpleNamespace(is_windows=True, id="windows")
    )
    monkeypatch.setattr("asmr_dubber.user_settings.load_user_settings", UserSettings)

    def import_pack(*args, **kwargs):
        binary = tmp_path / "runtimes/crispasr/bin/crispasr.exe"
        binary.parent.mkdir(parents=True)
        _fake_pe(binary, ["VCOMP140.DLL"])
        return 1

    monkeypatch.setattr(runtime_manager, "import_backend_model_packs", import_pack)
    monkeypatch.setattr(runtime_manager, "_uv_executable", lambda: pytest.fail("reinstall"))
    with pytest.raises(MissingDllError, match="微软 VC"):
        runtime_manager.install_backend("parakeet_nemo")


def test_missing_dll_during_launch_does_not_guess(tmp_path, monkeypatch):
    _windows(tmp_path, monkeypatch, [])
    binary = tmp_path / "crispasr.exe"
    _fake_pe(binary, [])
    for code in (3221225781, -1073741515):
        message = deps.parakeet_problem(binary, exit_code=code)
        assert str(code) in message and "0xC0000135" in message
        assert "无法确定文件名" in message and "VC++" not in message
    _fake_pe(binary, ["ggml.dll", "nvcuda.dll"])
    assert not deps.parakeet_problem(binary, system_only=True)
    assert deps.ADVICE_NVIDIA in deps.parakeet_problem(binary)
    assert deps.ADVICE_OTHER in deps.parakeet_problem(binary)


def test_project_and_model_buttons_open_the_right_runtime(tmp_path):
    import json

    from frontend_node import run_in_node

    binary = tmp_path / "crispasr.exe"
    _fake_pe(binary, ["missing-test.dll"])
    message = json.dumps(deps.parakeet_problem(binary))
    run_in_node(
        tmp_path,
        f"const error = {message};"
        """
const { refreshSteps } = await load('project_steps.js');
const { modelAction } = await load('models.js');
state.project = { manifest: 'p', sentences: [], settings: {} };
state.tasks = [{ status: 'failed', request: { project: 'p' }, kind: 'analyze', error }];
state.language = 'en';
refreshSteps();
const html = el('#projectError').innerHTML;
const action = modelAction({ id: 'parakeet_nemo', state: 'blocked', detail: error });
for (const item of [html, action]) {
  check(item.includes('data-set="logs"') && item.includes('data-check="parakeet_nemo"'), item);
  check(item.includes('Check runtime'), item);
}
check(html.includes('missing-test.dll') && html.includes('Settings → Logs'), html);
check(!/[\u4e00-\u9fff]/.test(html), html);
""",
    )
