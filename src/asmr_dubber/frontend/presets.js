import { $, $$, state, api, esc, t, guard, notice } from './session.js';
import { saveParameters } from './forms.js';

const same = (a, b) =>
  a === b || (typeof a === 'number' && typeof b === 'number' && Math.abs(a - b) < 1e-9) || String(a) === String(b);

const find = (id) => state.boot.presets.find((item) => item.id === id);
const valuesOf = (scope) => (scope === 'proj' ? state.project?.settings : state.boot.settings);

// A project can only take project-scoped settings; global defaults take all of them.
export function presetChanges(preset, scope) {
  const keys = scope === 'proj' ? preset.project_keys : Object.keys(preset.changes);
  return Object.fromEntries(keys.map((key) => [key, preset.changes[key]]));
}

export function presetDifferences(preset, scope, values = valuesOf(scope)) {
  if (!values) return [];
  return Object.entries(presetChanges(preset, scope))
    .filter(([key, wanted]) => !same(values[key], wanted))
    .map(([key, wanted]) => ({ key, current: values[key], wanted }));
}

export function renderPresets() {
  if (!state.boot?.presets) return;
  $$('.presetbox').forEach((box) => {
    const { scope, group } = box.dataset;
    const presets = state.boot.presets.filter((preset) => preset.group === group);
    const exact = presets.find((preset) => presetDifferences(preset, scope).length === 0);
    const buttons = presets
      .map(
        (preset) =>
          `<button type="button" data-preset="${esc(preset.id)}" data-preset-scope="${scope}" title="${esc(t(preset.description))}"${
            exact === preset ? ' class="on" aria-pressed="true"' : ' aria-pressed="false"'
          }>${esc(t(preset.label))}</button>`,
      )
      .join('');
    box.innerHTML = `<div class="field"><span class="fl">${t('质量')}</span><span class="control"><span class="seg">${buttons}</span></span></div>`;
  });
}

// The changes that turn a project into this product, with what is missing to finish it.
export async function productChanges(content) {
  if (content === 'subtitles') return { changes: { export_audio: false }, missing: '' };
  const preset = find(content === 'replacement' ? 'replacement' : 'bilingual');
  if (content !== 'replacement')
    return { changes: { export_audio: true, separation_mix_mode: preset.changes.separation_mix_mode }, missing: '' };
  const catalog = await api('models/list');
  const ready = (id) => catalog.items.find((entry) => entry.id === id)?.state === 'ready';
  const changes = { ...presetChanges(preset, 'proj'), export_audio: true };
  // The preferred backend is a separate install: switch to it only when it is ready.
  if (preset.prefer_requires && ready(preset.prefer_requires)) Object.assign(changes, preset.prefer);
  return { changes, missing: preset.requires && !ready(preset.requires) ? preset.requires : '' };
}

export async function applyProduct(content) {
  const { changes, missing } = await productChanges(content);
  // Finished dubs stay valid when only the mix changes, so their own settings are left alone.
  if (state.project.sentences.some((s) => s.tts_file))
    for (const key of Object.keys(changes)) if (key.startsWith('tts_')) delete changes[key];
  await saveParameters(changes, 'proj');
  if (missing) notice(t('完全配音需要人声分离模型，请先在“设置 → 模型”里下载。'), true);
}

export function contentOf(settings) {
  if (!settings.export_audio) return 'subtitles';
  return settings.separation_mix_mode === 'replace' ? 'replacement' : 'dubbing';
}

export function renderProduct(project) {
  const node = $('#product');
  if (node) node.value = contentOf(project.settings);
}

export function initializePresets() {
  window.addEventListener('forms-rendered', renderPresets);
  $('#product').onchange = guard(() => applyProduct($('#product').value));
  document.addEventListener(
    'click',
    guard(async (event) => {
      const button = event.target.closest('[data-preset]');
      if (!button) return;
      const { preset, presetScope } = button.dataset;
      await saveParameters(presetChanges(find(preset), presetScope), presetScope);
    }),
  );
}
