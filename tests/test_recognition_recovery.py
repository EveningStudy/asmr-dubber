from types import SimpleNamespace

import pytest
from frontend_node import run_in_node

from asmr_dubber import dll_dependencies as deps
from asmr_dubber.runtime_health import explain_runtime_error
from asmr_dubber.services import recovery


@pytest.mark.parametrize(
    ("message", "issue"),
    [
        ("Parakeet 识别失败（退出码 3221225781）", "dll"),
        ("退出码 -1073741515", "dll"),
        ("CrispASR 退出码 3221225477", "startup"),
        ("[WinError 193]", "incompatible"),
        ("0xc0000139", "incompatible"),
        ("exit code 3221225501", "unsupported"),
        ("0xc0000017", "ram"),
        ("[WinError 1455] 页面文件太小", "ram"),
        ("CUDA out of memory", "vram"),
        ("cuda driver version is insufficient", "driver"),
        ("CUDA error: no kernel image", "unsupported"),
        ("[WinError 112]", "disk"),
        ("[WinError 206]", "path"),
        ("[WinError 5] 拒绝访问", "access"),
        ("Parakeet/CrispASR 未安装完整", "missing"),
        ("人声分离模型还没有下载", "separation"),
        ("No module named torch", "module"),
        ("当前安装的 Parakeet 模型仅支持日语", "language"),
        ("未检测到可识别的语音", "speech"),
        ("未检测到语音：音频没有有效信号（数字静音）", "silent"),
        ("识别超时", "timeout"),
        ("unknown exception", "unknown"),
    ],
)
def test_classification(message, issue):
    assert recovery.classify(explain_runtime_error(message)) == [issue]


def test_dll_groups_prioritize_system_prerequisites_and_do_not_guess():
    names = ["ggml.dll", "MFPlat.DLL", "nvcuda.dll", "msvcp140.dll", "VCOMP140.DLL", "foo.dll"]
    missing = {name: ["test.exe"] for name in names}
    expected = ["vc", "media", "driver", "bundled", "other_dll"]
    assert recovery.classify("Parakeet 缺少运行所需的 DLL：" + "、".join(names) + "。") == expected
    result = recovery.report_result("\n".join(deps.describe_missing(missing)))
    assert result["issues"] == expected
    assert not result["passed"]
    assert recovery.classify("- 缺少 helper.dll（msvcp140.dll 需要）") == ["other_dll"]


def test_only_final_probe_counts_and_reboot_precedes_retry():
    inventory = "显卡驱动 nvcuda.dll：未发现\nvcruntime140.dll：系统目录未发现\n"
    passed = inventory + "通过：启动/依赖导入成功（不代表模型推理已验证）。"
    failed = inventory + explain_runtime_error("未通过：退出码 3221225781")
    marker = "\n\n修复后复检：\n"
    result = recovery.report_result(failed + marker + passed)
    assert result["passed"] and not result["issues"]
    result = recovery.report_result(passed + marker + failed)
    assert result["issues"] == ["unresolved"] and not result["passed"]
    result = recovery.report_result("需要手动重启 Windows" + marker + passed)
    assert result["issues"] == ["restart"] and not result["passed"]
    result = recovery.report_result("运行库修复未完成：用户取消安装")
    assert result["issues"] == ["vc_failed"] and not result["passed"]
    assert recovery.report_result("未通过：\n通过：启动/依赖导入成功")["passed"] is False


def test_only_recognition_step_and_active_model():
    request = {"kind": "auto", "project": "p"}
    task = {"request": request, "plans": {"p": {"stage": "analyze"}}}
    settings = SimpleNamespace(asr_backend="parakeet_nemo", separation_model="htdemucs.yaml")
    recovery.bind_recognition(request, settings)
    assert request["separation_id"] == "separation_demucs"
    assert request["backend"] == "parakeet_nemo"
    assert recovery.failure_issues(task, "", "API_KEY_INVALID") == ["key"]
    assert recovery.failure_issues(task, "", "PROJECT_CONFLICT") == []
    task["plans"]["p"]["stage"] = "translate"
    assert recovery.failure_issues(task, "", "API_KEY_INVALID") == []
    assert recovery.failure_issues(task, "DLL load failed", "DLL_LOAD_FAILED") == []


def test_recovery_dialog_actions_and_escaped_details(tmp_path):
    run_in_node(
        tmp_path,
        """
const {showFailure, recoveryButton} = await load('recovery.js');
const {modelAction} = await load('models.js');
const modal = el('#recovery');
modal.showModal = () => { modal.open = true; };
state.boot.health_backends = {parakeet_nemo:'Parakeet'};
const request = {kind:'analyze', project:'p', backend:'parakeet_nemo'};
const task = {id:'a', kind:'analyze', request, issues:['vc','media'], error:'<img onerror=bad>'};
const row = recoveryButton(task);
check(row.includes('data-recover="a"') && !row.includes('onerror'), row);
showFailure(task);
check(modal.innerHTML.includes('Windows 媒体功能'), modal.innerHTML);
check(modal.innerHTML.includes('&lt;img') && !modal.innerHTML.includes('<img'), modal.innerHTML);
check(modal.innerHTML.includes('<details class="more">'), modal.innerHTML);
const actions = {vc:'vc', media:'features', bundled:'backend', dll:'check', missing:'download',
  speech:'asr', unknown:'export', language:'switch', vram:'retry', disk:'storage', restart:'close'};
for (const [issue,action] of Object.entries(actions)) {
  showFailure({...task, issues:[issue]});
  check(modal.innerHTML.includes('data-fix="'+action+'"'), modal.innerHTML);
}
state.language = 'en';
showFailure(task);
check(!/[\u4e00-\u9fff]/.test(modal.innerHTML),modal.innerHTML);
const model = modelAction({id:'parakeet_nemo', state:'blocked', issues:['media']});
check(model.includes('data-recover-model="parakeet_nemo"'), model);
""",
    )
