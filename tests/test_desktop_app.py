"""The standalone Windows app: window launcher, resumed page state, sleep and video memory."""

import base64
import json
import re
import shutil
import subprocess
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest

from asmr_dubber import gpu_usage, power
from asmr_dubber.localization import catalog
from asmr_dubber.services import settings
from asmr_dubber.services import tasks as task_service
from asmr_dubber.services.tasks import Tasks

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "launcher/windows"
FRONTEND = files("asmr_dubber").joinpath("frontend")


def _module(name, **replacements):
    source = FRONTEND.joinpath(name).read_text(encoding="utf-8")
    for original, target in replacements.items():
        source = source.replace(f"'./{original}.js'", json.dumps(target))
    return "data:text/javascript;base64," + base64.b64encode(source.encode()).decode()


def _run_node(script):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required")
    result = subprocess.run(
        [node, "--input-type=module", "-"],
        input=script,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr


def test_window_is_the_default_and_the_choice_is_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("ASMR_DUBBER_HOME", str(tmp_path))
    assert settings.current().ui_mode == "window"
    settings.update({"ui_mode": "browser"})
    saved = json.loads((tmp_path / "config/interface.json").read_text(encoding="utf-8"))
    # The launcher reads this file itself, before the service runs.
    assert saved["ui_mode"] == "browser" and saved["open_browser"] is True
    assert settings.current().ui_mode == "browser"
    with pytest.raises(ValueError):
        settings.update({"ui_mode": "terminal"})


def test_launcher_has_no_console_and_bundles_its_window_component():
    build = (LAUNCHER / "build.ps1").read_text(encoding="utf-8-sig")
    assert "/target:winexe" in build and "/platform:x64" in build
    for name in (
        "Microsoft.Web.WebView2.Core.dll",
        "Microsoft.Web.WebView2.WinForms.dll",
        "WebView2Loader.dll",
        "LICENSE.txt",
    ):
        assert (LAUNCHER / "webview2" / name).is_file(), name
    sources = "\n".join(path.read_text(encoding="utf-8") for path in LAUNCHER.glob("*.cs"))
    # Files unpacked from a downloaded ZIP carry a web mark that Assembly.LoadFrom refuses.
    assert "Assembly.Load(File.ReadAllBytes" in sources
    assert "CloseReason.WindowsShutDown" in sources
    for preference in ("ui_language", "ui_mode", "open_browser"):
        assert f'\\"{preference}\\"' in sources and preference in settings.Settings.model_fields
    # Messages the page sends and the window understands must stay in step.
    page = "".join(
        FRONTEND.joinpath(name).read_text(encoding="utf-8")
        for name in ("app.js", "desktop.js", "updates.js")
    )
    sent = set(re.findall(r"type: '(\w+)'", page))
    assert sent == set(re.findall(r'type == "(\w+)"', sources))


def test_running_tasks_keep_the_computer_awake(tmp_path, monkeypatch):
    calls = []

    class Awake:
        def __enter__(self):
            calls.append("on")

        def __exit__(self, *_):
            calls.append("off")

    monkeypatch.setattr(task_service, "keep_awake", Awake)

    def execute(request, report, token, reference):
        calls.append("work")
        if request["kind"] == "export":
            raise ValueError("broken")
        return {}

    tasks = Tasks(execute, tmp_path / "tasks.json")
    for kind in ("analyze", "export"):
        identifier = tasks.start({"kind": kind}, kind)["id"]
        for _ in range(200):
            if tasks.get(identifier)["status"] not in task_service.ACTIVE:
                break
            __import__("time").sleep(0.01)
    assert calls == ["on", "work", "off"] * 2
    with power.keep_awake():
        pass


def test_program_that_takes_the_video_memory_is_named(monkeypatch):
    gib = gpu_usage.GIB
    paths = {1: r"C:\Apps\wall.exe", 2: r"C:\Windows\System32\dwm.exe", 3: r"C:\Apps\small.exe"}
    counters = {
        "pid_1_luid_0x0_0xA_phys_0": 8 * gib,
        "pid_2_luid_0x0_0xA_phys_0": 2 * gib,
        "pid_3_luid_0x0_0xA_phys_0": gib // 4,
        "pid_1_luid_0x0_0xB_phys_0": gib // 8,  # integrated graphics
    }
    cards = {"luid_0x0_0xA_phys_0": 10 * gib + gib // 4, "luid_0x0_0xB_phys_0": gib // 8}

    def counter_values(path):
        # "Dedicated Usage" of a process is known to be far too high at times.
        assert "Process" not in path or path.endswith("Local Usage")
        return counters if "Process" in path else cards

    monkeypatch.setattr(gpu_usage, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(gpu_usage, "_counter_values", counter_values)
    monkeypatch.setattr(gpu_usage, "_program_path", lambda pid: paths[pid])
    monkeypatch.setattr(gpu_usage, "_is_ours", lambda path: False)
    values = gpu_usage.busy_values(12.0)
    assert values == {"program": "wall.exe", "used": "8.0", "free": "1.8"}
    assert gpu_usage.VRAM_BUSY in catalog()
    # A large card still has room, and our own models are never blamed.
    assert gpu_usage.busy_values(24.0) is None
    monkeypatch.setattr(gpu_usage, "_is_ours", lambda path: "wall" in path)
    assert gpu_usage.busy_values(12.0) is None
    monkeypatch.setattr(gpu_usage, "_counter_values", lambda path: {})
    assert gpu_usage.busy_values(12.0) is None
    assert gpu_usage.busy_values(None) is None


def test_page_renews_its_session_once_and_reports_a_lost_connection():
    _run_node(f"""
const meta = {{ content: 'old' }};
globalThis.document = {{ querySelector: () => meta, querySelectorAll: () => [] }};
globalThis.window = new EventTarget();
let renewed = 0;
window.addEventListener('session-renewed', () => renewed++);
const answer = (status, value) => ({{
  ok: status < 400, status, statusText: '', json: async () => value, text: async () => value,
}});
const calls = [];
let current = 'new', down = false;
globalThis.fetch = async (url, options) => {{
  if (down) throw new TypeError('Failed to fetch');
  if (url === '/') return answer(200, `<meta name="asmr-session" content="${{current}}">`);
  calls.push([url, options.headers['X-ASMR-Token']]);
  if (options.headers['X-ASMR-Token'] !== current)
    return answer(403, {{ error: 'Invalid session token' }});
  return answer(200, {{ ok: true }});
}};
const {{ api, OfflineError }} = await import({json.dumps(_module("session.js"))});
const both = await Promise.all([api('a'), api('b')]);
if (!both.every((item) => item.ok) || renewed !== 1 || calls.length !== 4)
  throw new Error(JSON.stringify([both, renewed, calls]));
// A token that stays invalid must not loop.
globalThis.fetch = async (url) =>
  url === '/' ? answer(200, 'content="x"') : answer(403, {{ error: 'Invalid session token' }});
await api('c').then(() => {{ throw new Error('accepted'); }}, (error) => {{
  if (error.message !== 'Invalid session token') throw error;
}});
globalThis.fetch = async () => {{ throw new TypeError('Failed to fetch'); }};
await api('d').then(() => {{ throw new Error('accepted'); }}, (error) => {{
  if (!(error instanceof OfflineError)) throw error;
}});
""")


def test_page_returns_to_running_work_and_lists_interrupted_work():
    session = _module("session.js")
    view = _module("batch_view.js", session=session)
    panel = _module("task_panel.js", session=session, batch_view=view)
    _run_node(f"""
const {{ state }} = await import({json.dumps(session)});
const {{ runningView }} = await import({json.dumps(_module("resume.js", session=session))});
const {{ taskProgress }} = await import({json.dumps(_module("desktop.js", session=session))});
const {{ interruptedTasks }} = await import({json.dumps(panel)});
const same = (a, b) => {{
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(JSON.stringify([a, b]));
}};
const blank = {{ request: {{}}, current: 0, total: 0, started_at: 1 }};
const task = (kind, status, extra) => ({{ kind, status, resource: kind, ...blank, ...extra }});
same(runningView([task('download', 'running'), task('batch', 'completed')]), null);
same(runningView([task('batch', 'running')]), {{ page: 'batch' }});
same(runningView([task('synthesize', 'running', {{ request: {{ project: 'p' }} }})]),
  {{ page: 'project', project: 'p', step: 3 }});
same(taskProgress([]), {{ active: 0, percent: null, kind: '' }});
same(taskProgress([
  task('health', 'running', {{ started_at: 9, current: 1, total: 1 }}),
  task('synthesize', 'running', {{ started_at: 2, current: 1, total: 3 }}),
]), {{ active: 2, percent: 33, kind: 'synthesize' }});
// Only the latest attempt counts, and hidden entries stay hidden.
same(interruptedTasks([
  task('a', 'interrupted'), task('a', 'completed'),
  task('b', 'interrupted', {{ hidden: true }}), task('c', 'interrupted'),
]).map((item) => item.kind), ['c']);
""")


def test_new_page_modules_are_translated():
    translations = catalog()
    for name in ("desktop.js", "resume.js", "session.js", "task_panel.js", "notify.js"):
        source = FRONTEND.joinpath(name).read_text(encoding="utf-8")
        for text in re.findall(r"'([^'$\n]*[一-鿿][^'\n]*)'", source):
            assert text in translations or name == "session.js", f"{name}: {text}"


def test_remaining_time_ignores_model_loading():
    session = _module("session.js")
    view = _module("batch_view.js", session=session)
    panel = _module("task_panel.js", session=session, batch_view=view)
    _run_node(f"""
const {{ remainingSeconds }} = await import({json.dumps(panel)});
const task = (current) => ({{ id: 'x', kind: 'synthesize', request: {{}}, current, total: 10 }});
const same = (a, b) => {{ if (a !== b) throw new Error(`${{a}} ${{b}}`); }};
same(remainingSeconds(task(0), 60), null);
same(remainingSeconds(task(1), 100), null);
same(remainingSeconds(task(2), 102), null);
// Four sentences in eight seconds: six more need about ten, whatever the loading took.
same(remainingSeconds(task(5), 108), 10);
same(remainingSeconds(task(10), 118), null);
""")


def test_page_names_its_program_folder_so_another_copy_is_not_reused():
    from asmr_dubber.http_server import PROGRAM_ROOT

    root = Path(__file__).resolve().parents[1]
    assert Path(unquote(PROGRAM_ROOT)).resolve() == root
    html = files("asmr_dubber").joinpath("frontend", "index.html").read_text(encoding="utf-8")
    assert 'name="asmr-program" content="__PROGRAM_ROOT__"' in html
    backend = (root / "launcher/windows/LauncherBackend.cs").read_text(encoding="utf-8")
    assert "if (BelongsTo(running, root))" in backend
