import {
  $, $$, state, api, esc, t, icon, options, enqueueSave, upload, chooseFile, guard, startTask,
} from './session.js';

const MULTILINE = /prompt|params$|extra_body$|^autoflow_timestamp_footer$|^tts_pronunciation_glossary$/;
// A full dub reads its own copy of these settings.
const BILINGUAL_ONLY = /^(chinese_(?!channel_routing)|normalize_chinese|match_source)/;

const find = (key) => state.boot.parameters.find((item) => item.key === key);
const valuesOf = (scope) => (scope === 'proj' ? state.project?.settings : state.boot.settings);
// Parameters that hold JSON are stored with spaces, the built-in values without.
const bare = (value) => (/^\s*\{/.test(value) ? String(value).replace(/\s/g, '') : JSON.stringify(value));
const same = (a, b) =>
  a === b || (a == null && b === '') || (typeof a === 'number' && typeof b === 'number' && Math.abs(a - b) < 1e-9) ||
  bare(a) === bare(b);

// Search matches the Chinese label, its English translation, the group and the key.
export function matchesQuery(parameter, query) {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  const locales = state.boot.locales || {};
  return [parameter.label, locales[parameter.label], parameter.key, parameter.group, locales[parameter.group], parameter.hint]
    .some((text) => String(text || '').toLowerCase().includes(needle));
}

// Some parameters show one name for a combination of several stored values.
function shownValue(parameter, values) {
  const mapping = parameter.display_conditions || parameter.display_values;
  if (!mapping) return values[parameter.key];
  return Object.entries(mapping).find(([, fields]) =>
    Object.entries(fields).every(([name, value]) => same(values[name], value)),
  )?.[0];
}

// The value to go back to; models and voices follow the service that is selected.
export function recommended(parameter, values) {
  const { choices } = state.boot;
  if (parameter.key === 'asr_model') return choices.asr[values.asr_backend]?.default_model;
  if (parameter.key === 'tts_model') return choices.tts[values.tts_backend]?.default_model;
  if (parameter.key === 'tts_voice') return choices.tts[values.tts_backend]?.default_voice;
  if (parameter.key === 'translation_model') return choices.translation[values.translation_provider]?.default_model;
  if (parameter.key === 'translation_base_url') return choices.translation[values.translation_provider]?.base_url;
  return shownValue(parameter, Object.fromEntries(state.boot.parameters.map((item) => [item.key, item.default])));
}

function describe(parameter, value) {
  if (typeof value === 'boolean') return t(value ? '开' : '关');
  const choice = (parameter.display_options || parameter.options || []).find((item) => same(item[1], value));
  if (choice) return t(choice[0]);
  if (value == null || value === '' || value?.length === 0) return parameter.key.startsWith('translation_prompt') ? t('内置') : '—';
  return Array.isArray(value) ? value.join(', ') : `${value}${parameter.unit ? ` ${t(parameter.unit)}` : ''}`;
}

function relevant(parameter, values) {
  if (!values.export_audio) return parameter.panel !== 'mix' || ['export_audio', 'export_subtitles'].includes(parameter.key);
  return values.separation_mix_mode !== 'replace' || !BILINGUAL_ONLY.test(parameter.key);
}

function visible(parameter, box, values, language) {
  const conditions = { ...values, source_language: language, asmr_vad_ready: state.boot.choices.asmr_vad_ready };
  const matches = (rule) => Object.entries(rule).every(([key, allowed]) => allowed.includes(conditions[key]));
  return (
    !parameter.hidden &&
    box.dataset.panels.split(',').includes(parameter.panel) &&
    (box.dataset.scope !== 'proj' || (parameter.scope === 'project' && relevant(parameter, values))) &&
    matches(parameter.visible_when) &&
    (!parameter.visible_any || parameter.visible_any.some(matches))
  );
}

const listedKeys = (box) => (box.dataset.keys || '').split(',').filter(Boolean).map((entry) => entry.split(':'));

// `data-keys` names the settings a form shows, in order; `data-part="rest"` shows what is left.
function selectedParameters(box, values, language) {
  const shown = (parameter) => parameter && visible(parameter, box, values, language);
  if (box.dataset.part !== 'rest')
    return listedKeys(box).map(([key, label]) => [find(key), label]).filter(([parameter]) => shown(parameter));
  const table = box.classList.contains('table');
  const query = table ? state.paramQuery : '';
  const elsewhere = new Set((box.dataset.except || '').split(','));
  if (!query.trim())
    for (const other of $$('.schema[data-keys]', box.closest('.stepview, #settings')))
      listedKeys(other).forEach(([key]) => elsewhere.add(key));
  return state.boot.parameters
    .filter(
      (parameter) =>
        !elsewhere.has(parameter.key) &&
        shown(parameter) &&
        matchesQuery(parameter, query) &&
        (!table || !state.onlyChanged || !same(shownValue(parameter, values), recommended(parameter, values))),
    )
    .map((parameter) => [parameter]);
}

export function renderForms() {
  if (!state.boot) return;
  const focused = document.activeElement?.dataset;
  const focus = focused?.param ? `[data-param="${focused.param}"][data-scope="${focused.scope}"]` : '';
  $$('.schema').forEach((box) => {
    const { scope } = box.dataset;
    const values = valuesOf(scope);
    if (!values) {
      box.innerHTML = '';
      return;
    }
    const language = scope === 'proj' ? state.project.source_language : values.default_source_language;
    const table = box.classList.contains('table');
    const groups = new Map();
    for (const [parameter, label] of selectedParameters(box, values, language)) {
      const group = box.dataset.part === 'rest' ? parameter.group : '';
      if (!groups.has(group)) groups.set(group, []);
      groups.get(group).push(fieldHTML(parameter, label, values, scope, language, table));
    }
    box.innerHTML = [...groups]
      .map(([group, rows]) => `<div class="group">${group ? `<b>${esc(t(group))}</b>` : ''}${rows.join('')}</div>`)
      .join('');
  });
  const empty = $('#noParameters');
  if (empty) empty.hidden = Boolean($(`.schema.table${state.paramQuery.trim() ? '' : '.on'} .field`));
  if (focus && !document.activeElement?.dataset?.param) $(focus)?.focus({ preventScroll: true });
  window.dispatchEvent(new Event('forms-rendered'));
}

function choicesOf(parameter, values, language, value) {
  let choices = parameter.display_options || parameter.options;
  if (parameter.options_source && !parameter.display_options) {
    const source = parameter.options_source;
    const list = state.boot.choices[source.domain][values[source.dependency]]?.[source.attribute] || [];
    choices = (Array.isArray(list) ? list : list[language] || []).map((item) => [item, item]);
  }
  if (parameter.options_when) {
    const conditions = { ...values, source_language: language, asmr_vad_ready: state.boot.choices.asmr_vad_ready };
    choices = choices.filter(([, item]) =>
      Object.entries(parameter.options_when[item] || {}).every(([key, allowed]) => allowed.includes(conditions[key])),
    );
  }
  if (!choices?.length) return choices;
  // A stored value that is no longer offered stays visible instead of silently changing.
  const known = new Set(choices.map((item) => String(item[1])));
  const extra = (parameter.type === 'array' ? value || [] : value == null ? [] : [value]).filter((item) => !known.has(String(item)));
  return [...extra.map((item) => [String(item), item]), ...choices];
}

function promptPlaceholder(key, language) {
  const own = key.match(/_(ja|en|zh)$/)?.[1] || language;
  return state.boot.choices.translation_prompts[own] || '';
}

function control(parameter, name, values, scope, language) {
  const { key } = parameter;
  const id = `${scope}-${key}-${Math.random().toString(36).slice(2)}`;
  const value = shownValue(parameter, values);
  const choices = choicesOf(parameter, values, language, value);
  const data = `id="${id}" data-param="${key}" data-scope="${scope}"`;
  let input;
  if (parameter.type === 'boolean' && !parameter.display_options)
    input = `<button type="button" class="switch${value ? ' on' : ''}" role="switch" aria-checked="${!!value}" aria-label="${esc(t(name))}" ${data}></button>`;
  else if (choices?.length && parameter.custom)
    input = `<input type="text" list="${id}-options" value="${esc(value)}" ${data}><datalist id="${id}-options">${options(choices, value)}</datalist>`;
  else if (choices?.length && parameter.type === 'array')
    input = `<select multiple ${data}>${choices.map(([label, item]) => `<option value="${esc(item)}"${value.includes(item) ? ' selected' : ''}>${esc(t(label))}</option>`).join('')}</select>`;
  else if (choices?.length) input = `<select ${data}>${options(choices, value)}</select>`;
  else if (['number', 'integer'].includes(parameter.type))
    input = `<span class="numf"><input type="number" value="${esc(value)}" step="${parameter.type === 'integer' ? '1' : 'any'}"${parameter.minimum != null ? ` min="${parameter.minimum}"` : ''}${parameter.maximum != null ? ` max="${parameter.maximum}"` : ''} ${data}>${parameter.unit ? esc(t(parameter.unit)) : ''}</span>`;
  else if (parameter.type === 'array' || MULTILINE.test(key))
    input = `<textarea class="mono" rows="3"${key.startsWith('translation_prompt') ? ` placeholder="${esc(promptPlaceholder(key, language))}"` : ''} ${data}>${esc(parameter.type === 'array' ? JSON.stringify(value) : value)}</textarea>`;
  else {
    const usual = key === 'projects_root' ? ` placeholder="${esc(state.boot.default_projects_root)}"` : '';
    input = `<input type="text" value="${esc(value)}"${usual} ${data}>`;
  }
  if (key.endsWith('_audio'))
    input += `<button class="btn" data-reference-upload="${key}" data-scope="${scope}">${t('选择文件')}</button>`;
  if (key === 'projects_root') input += `<button class="btn" data-folder="${id}">${t('更改')}</button>`;
  if (key === 'tts_voice' && values.tts_backend === 'edge_tts')
    input += `<button class="btn icon quiet" data-preview-voice="${esc(value)}" aria-label="${t('试听')}">${icon('play')}</button>`;
  return { id, input };
}

function fieldHTML(parameter, label, values, scope, language, table) {
  const name = label || parameter.label;
  const { id, input } = control(parameter, name, values, scope, language);
  const hint = parameter.hint ? esc(t(parameter.hint)) : '';
  // Only the full table has room for explanations; elsewhere they wait under the pointer.
  const heading = `<label class="fl" for="${id}"${hint && !table ? ` title="${hint}"` : ''}>${esc(t(name))}${hint && table ? `<small class="faint">${hint}</small>` : ''}</label>`;
  const caption = `${heading}<span class="control">${input}</span>`;
  if (!table) {
    // A narrow column has no room for a prompt beside its label.
    const wide = input.startsWith('<textarea');
    const kind = wide ? ' col' : input.startsWith('<button') ? ' sw' : '';
    return `<div class="field${kind}">${caption}</div>`;
  }
  const wanted = recommended(parameter, values);
  const changed = !same(shownValue(parameter, values), wanted);
  const text = describe(parameter, wanted);
  return `<div class="field${changed ? ' changed' : ''}">${caption}<span class="rec" title="${esc(text)}">${esc(text)}</span>${
    changed ? `<button class="btn quiet icon" data-restore="${parameter.key}" data-scope="${scope}" title="${t('恢复推荐值')}" aria-label="${t('恢复推荐值')}">${icon('undo')}</button>` : '<span></span>'
  }</div>`;
}

export function saveParameters(changes, scope) {
  return enqueueSave(async () => {
    try {
      const request = { changes };
      if (scope === 'proj') {
        request.project = state.project.manifest;
        request.revision = state.project.revision;
      }
      const result = await api('settings/update', request);
      if (scope === 'proj') state.project = await api('projects/get', { project: state.project.manifest });
      else state.boot.settings = result;
      window.dispatchEvent(new CustomEvent('settings-changed', { detail: changes }));
    } finally {
      renderForms();
    }
  });
}

function readValue(node, parameter) {
  if (parameter.type === 'array')
    return node.multiple ? [...node.selectedOptions].map((option) => option.value) : JSON.parse(node.value);
  if (['number', 'integer'].includes(parameter.type)) {
    // An emptied number box is not zero: clear nullable values, otherwise restore the saved one.
    if (node.value.trim() === '') return parameter.nullable ? null : undefined;
    return Number(node.value);
  }
  return parameter.nullable && node.value === '' ? null : node.value;
}

const losesTranslations = (key, value, scope) =>
  scope === 'proj' &&
  key === 'tts_target_language' &&
  value !== state.project?.settings?.tts_target_language &&
  state.project?.sentences?.some((s) => Boolean(s.target_text ?? s.zh_text));

export function initializeForms() {
  state.onlyChanged = false;
  document.addEventListener(
    'change',
    guard(async (event) => {
      const node = event.target;
      if (!node.dataset.param) return;
      const parameter = find(node.dataset.param);
      const value = readValue(node, parameter);
      if (
        value === undefined ||
        (losesTranslations(parameter.key, value, node.dataset.scope) &&
          !window.confirm(t('更换语言会清空现有的译文和配音。继续吗？')))
      ) {
        renderForms();
        return;
      }
      await saveParameters({ [parameter.key]: value }, node.dataset.scope);
    }),
  );
  $('#paramSearch').addEventListener('input', (event) => {
    state.paramQuery = event.target.value;
    event.target.closest('.setview').classList.toggle('searching', Boolean(state.paramQuery.trim()));
    renderForms();
  });
  $('#onlyChanged').onclick = () => {
    state.onlyChanged = !state.onlyChanged;
    $('#onlyChanged').setAttribute('aria-checked', String(state.onlyChanged));
    renderForms();
  };
  $('#advTabs').onclick = (event) => {
    const tab = event.target.closest('[data-adv]')?.dataset.adv;
    if (!tab) return;
    $$('#advTabs button').forEach((button) => button.classList.toggle('on', button.dataset.adv === tab));
    $$('.schema.table').forEach((box) => box.classList.toggle('on', box.dataset.advtab === tab));
    renderForms();
  };
  document.addEventListener(
    'click',
    guard(async (event) => {
      const restore = event.target.closest('[data-restore]');
      if (restore) {
        const { restore: key, scope } = restore.dataset;
        await saveParameters({ [key]: recommended(find(key), valuesOf(scope)) }, scope);
        return;
      }
      const preview = event.target.closest('[data-preview-voice]');
      if (preview) {
        await startTask('preview_edge', { voice: preview.dataset.previewVoice }, false);
        return;
      }
      const toggle = event.target.closest('button[data-param]');
      if (toggle) {
        const next = toggle.getAttribute('aria-checked') !== 'true';
        await saveParameters({ [toggle.dataset.param]: next }, toggle.dataset.scope);
        return;
      }
      const uploadButton = event.target.closest('[data-reference-upload]');
      if (uploadButton) {
        const file = await chooseFile('audio/*');
        if (!file) return;
        const owned = await upload(file);
        const stored = await api('settings/reference-upload', { path: owned.path });
        await saveParameters({ [uploadButton.dataset.referenceUpload]: stored.path }, uploadButton.dataset.scope);
        return;
      }
      const folder = event.target.closest('[data-folder]');
      if (folder) {
        const result = await api('files/folder');
        const input = document.getElementById(folder.dataset.folder);
        if (!result.path || !input) return;
        input.value = result.path;
        input.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }),
  );
}
