"""Run the browser modules in Node: they are plain ES modules, so no build and no browser."""

from __future__ import annotations

import json
import shutil
import subprocess
from importlib.resources import files
from pathlib import Path

import pytest

from asmr_dubber.localization import catalog

FRONTEND = Path(str(files("asmr_dubber").joinpath("frontend")))

# Just enough of a page for the modules to load and to write their markup somewhere.
_PAGE = """
const nothing = () => {};
const dom = new Map();
globalThis.el = (id) => {
  if (!dom.has(id)) {
    dom.set(id, {
      id, innerHTML: '', textContent: '', value: '', hidden: false, disabled: false,
      dataset: {}, style: {}, scrollTop: 0, clientHeight: 480, clientWidth: 800,
      classList: { add: nothing, remove: nothing, toggle: nothing, contains: () => false },
      addEventListener: nothing, removeEventListener: nothing, focus: nothing,
      setAttribute: nothing, removeAttribute: nothing, closest: () => null,
      querySelector: (part) => el(`${id} ${part}`), querySelectorAll: () => [],
    });
  }
  return dom.get(id);
};
Object.assign(globalThis, {
  window: {
    devicePixelRatio: 1, addEventListener: nothing, dispatchEvent: nothing,
    getSelection: () => null, location: { hash: '', search: '' },
    matchMedia: () => ({ matches: false, addEventListener: nothing }),
  },
  document: {
    documentElement: { lang: 'zh-CN', dataset: {}, style: {} }, activeElement: null,
    body: el('body'), querySelector: el, querySelectorAll: () => [],
    getElementById: (id) => el('#' + id),
    addEventListener: nothing, createElement: () => el('created'),
  },
  requestAnimationFrame: (run) => run(),
  Audio: class { pause() {} removeAttribute() {} addEventListener() {} },
  CSS: { escape: String },
});
globalThis.check = (value, message) => { if (!value) throw new Error(message); };
globalThis.same = (actual, expected) => {
  const [a, b] = [JSON.stringify(actual), JSON.stringify(expected)];
  if (a !== b) throw new Error(`expected ${b}, got ${a}`);
};
globalThis.line = (number, extra = {}) => ({
  id: 's' + String(number).padStart(6, '0'), enabled: true, status: 'translated', speaker_id: null,
  start_seconds: number * 2, end_seconds: number * 2 + 1.5, source_text: 'テスト' + number,
  target_text: '测试' + number, zh_text: '测试' + number,
  original_audio_enabled: null, original_audio_gain_db: 0,
  chinese_audio_enabled: true, chinese_audio_gain_db: 0, tts_candidates: [], ...extra,
});
"""


def run_in_node(tmp_path: Path, script: str) -> str:
    """Run ``script`` with ``load('projects.js')`` and ``state`` at hand; return what it prints."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required")
    folder = tmp_path / "frontend"
    folder.mkdir(exist_ok=True)
    for module in FRONTEND.glob("*.js"):
        shutil.copyfile(module, folder / module.name)
    (folder / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    locales = json.dumps(catalog(), ensure_ascii=False)
    (folder / "test-run.js").write_text(
        f"{_PAGE}\nconst load = (name) => import('./' + name);\n"
        "const { state, t } = await load('session.js');\n"
        f"state.boot = {{ labels: {{}}, settings: {{}}, locales: {locales} }};\n"
        f"state.boot.choices = {{ tts: {{}} }};\nstate.tasks = [];\n{script}\nprocess.exit(0);",
        encoding="utf-8",
    )
    done = subprocess.run(
        [node, "test-run.js"], cwd=folder, capture_output=True, text=True, encoding="utf-8"
    )
    assert done.returncode == 0, done.stderr
    return done.stdout
