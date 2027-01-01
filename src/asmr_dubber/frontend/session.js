export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const state = {
  boot: null,
  project: null,
  tasks: [],
  queue: [],
  page: 'home',
  step: 1,
  filter: 'all',
  speakerFilter: 'all',
  picked: new Set(),
  language: 'zh',
  saveChain: Promise.resolve(),
  saveError: null,
  seenTasks: new Set(),
  paramQuery: '',
  timing: null,
};
export const ACTIVE = ['queued', 'running', 'cancelling'];
export const isActive = (task) => ACTIVE.includes(task.status);
export const icon = (name) => `<svg class="ic"><use href="#i-${name}"/></svg>`;
export function setPlaying(playing) {
  $('#playSource')?.classList?.toggle('playing', playing);
}
const audioStoppers = new Map();
export function registerAudioStopper(key, fn) {
  audioStoppers.set(key, fn);
}
export function stopAllAudio(except = null) {
  const source = typeof document !== 'undefined' ? $('#sourcePlayer') : null;
  const dub = typeof document !== 'undefined' ? $('#dubPlayer') : null;
  if (except !== 'source' && except !== 'transport') source?.pause?.();
  if (except !== 'dub' && except !== 'transport') dub?.pause?.();
  if (typeof document !== 'undefined') {
    for (const audio of $$('audio')) {
      if (audio === except) continue;
      if ((except === 'source' || except === 'transport') && audio === source) continue;
      if ((except === 'dub' || except === 'transport') && audio === dub) continue;
      if (typeof audio.pause === 'function') audio.pause();
    }
    if (except !== 'source' && except !== 'transport') setPlaying(false);
  }
  for (const [key, fn] of audioStoppers) {
    if (key !== except) fn();
  }
}
if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
  document.addEventListener(
    'play',
    (event) => {
      const target = event.target;
      if (target?.tagName !== 'AUDIO' || target.id === 'sourcePlayer' || target.id === 'dubPlayer') return;
      stopAllAudio(target);
    },
    true,
  );
}
export const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
let templateSource,
  templates = [];
function translatedText(source) {
  const locales = state.boot?.locales || {};
  if (locales[source]) return locales[source];
  const prefix = source.match(/^(\[\d+\/\d+\]\s*)(.*)$/);
  if (prefix) return prefix[1] + translatedText(prefix[2]);
  if (templateSource !== locales) {
    templateSource = locales;
    templates = Object.entries(locales)
      .filter(([key]) => /\{\w+\}/.test(key))
      .sort((a, b) => b[0].length - a[0].length)
      .map(([key, text]) => {
        const names = [...key.matchAll(/\{(\w+)\}/g)].map((match) => match[1]);
        const pattern = key
          .split(/(\{\w+\})/)
          .map((part) => (/^\{\w+\}$/.test(part) ? '(.+?)' : part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')))
          .join('');
        return { pattern: new RegExp(`^${pattern}$`), names, text };
      });
  }
  for (const template of templates) {
    const match = source.match(template.pattern);
    if (!match) continue;
    return template.text.replace(/\{(\w+)\}/g, (_, name) => {
      const value = match[template.names.indexOf(name) + 1];
      return locales[value] || value;
    });
  }
  return source
    .split(' · ')
    .map((part) => locales[part] || part)
    .join(' · ');
}
export function t(source, values = {}) {
  const label = state.boot?.labels[source] || source;
  let text =
    state.language === 'en'
      ? state.boot?.locales[source] || String(label).split('\n').map(translatedText).join('\n')
      : label;
  for (const [key, value] of Object.entries(values)) text = text.replaceAll(`{${key}}`, String(value));
  return text;
}
// A button to the settings page that a message sends people to, if it names one.
const SETTINGS_PAGES = [['设置 → 日志', 'logs'], ['设置 → 模型', 'models'], ['设置 → 在线服务', 'keys']];
export function settingsLink(message) {
  const page = SETTINGS_PAGES.find(([name]) => message?.includes(name));
  if (page?.[1] === 'logs' && message.includes('Parakeet / CrispASR'))
    return `<button type="button" class="btn small" data-go="settings" data-set="logs" data-check="parakeet_nemo">${t('检查运行环境')}</button>`;
  return page ? `<button type="button" class="btn small" data-go="settings" data-set="${page[1]}">${t('去设置')}</button>` : '';
}
export function localize(root = document) {
  $$('[data-i18n]', root).forEach((node) => {
    node.dataset.i18nSource ||= node.textContent;
    node.textContent = t(node.dataset.i18nSource);
  });
  $$('[data-placeholder]', root).forEach((node) => (node.placeholder = t(node.dataset.placeholder)));
  $$('[aria-label]', root).forEach((node) => {
    node.dataset.ariaSource ||= node.getAttribute('aria-label');
    node.setAttribute('aria-label', t(node.dataset.ariaSource));
  });
  // Toolbar buttons lose their text in a narrow window.
  $$('[data-tip]', root).forEach((node) => (node.title = node.textContent.trim() || node.getAttribute('aria-label') || ''));
  document.documentElement.lang = state.language === 'en' ? 'en' : 'zh-CN';
}
export class OfflineError extends Error {}
const sessionToken = () => $('meta[name="asmr-session"]').content;
let renewing = null;
// A restarted server hands out a new token; the page shell always carries the current one.
function renewSession(rejected) {
  if (sessionToken() !== rejected) return Promise.resolve(true);
  renewing ||= fetch('/', { cache: 'no-store' })
    .then((response) => (response.ok ? response.text() : ''))
    .then((html) => {
      const token = html.match(/name="asmr-session" content="([^"]+)"/)?.[1];
      if (!token || token === rejected) return false;
      $('meta[name="asmr-session"]').content = token;
      window.dispatchEvent(new Event('session-renewed'));
      return true;
    })
    .catch(() => false)
    .finally(() => (renewing = null));
  return renewing;
}
async function send(route, headers, body, retry = true) {
  const token = sessionToken();
  let response;
  try {
    response = await fetch(`/api/${route}`, { method: 'POST', headers: { ...headers, 'X-ASMR-Token': token }, body });
  } catch {
    throw new OfflineError(t('与后台的连接断开了，正在自动重连。如果已经关闭 ASMR Dubber，请重新打开。'));
  }
  const result = await response.json();
  if (response.ok) return result;
  // The request was refused before it ran, so sending it once more cannot repeat any work.
  if (retry && response.status === 403 && result.error === 'Invalid session token' && (await renewSession(token)))
    return send(route, headers, body, false);
  throw new Error(result.detail || result.error || response.statusText);
}
export const api = (route, data = {}) => send(route, { 'Content-Type': 'application/json' }, JSON.stringify(data));
export const upload = (file) => send('uploads', { 'X-Filename': encodeURIComponent(file.name) }, file);
let noticeTimer, lastNotice = '', lastNoticeAt = 0;
export function notice(message, error = false, { dedupe = false, sticky = false } = {}) {
  const signature = `${error}:${message}`;
  if (dedupe && signature === lastNotice && Date.now() - lastNoticeAt < 30000) return;
  lastNotice = signature;
  lastNoticeAt = Date.now();
  clearTimeout(noticeTimer);
  const box = $('#notice');
  if (!box) return;
  box.innerHTML = `<span>${esc(t(String(message)))}</span><button type="button" aria-label="${esc(t('关闭'))}">×</button>`;
  box.querySelector('button').onclick = () => { box.hidden = true; clearTimeout(noticeTimer); };
  box.hidden = false;
  box.classList.toggle('error', error);
  if (!sticky) noticeTimer = setTimeout(() => (box.hidden = true), error ? 10000 : 5000);
}
export function guard(action) {
  return async (event) => {
    try {
      await action(event);
    } catch (error) {
      notice(error.message, true);
    }
  };
}
export function enqueueSave(action) {
  const operation = state.saveChain.then(action);
  state.saveChain = operation.then(
    () => {
      state.saveError = null;
      const box = $('#saveState');
      if (box) box.textContent = '';
    },
    (error) => {
      state.saveError = error;
      const box = $('#saveState');
      if (box) box.textContent = t('保存失败，草稿已保留');
      notice(error.message, true);
    },
  );
  return operation;
}
export async function flushSaves({ ignoreError = false } = {}) {
  await state.saveChain;
  const error = state.saveError;
  state.saveError = null;
  if (error && !ignoreError) throw error;
}
export const time = (value) => {
  const n = Number(value || 0);
  return `${Math.floor(n / 60)
    .toString()
    .padStart(2, '0')}:${(n % 60).toFixed(1).padStart(4, '0')}`;
};
// 12:09 or 1:04:20, for reading; `time` keeps the tenths that editing needs.
export function clock(value) {
  const total = Math.max(0, Math.floor(Number(value) || 0));
  const parts = [Math.floor(total / 60) % 60, total % 60].map((n) => String(n).padStart(2, '0'));
  return total >= 3600 ? `${Math.floor(total / 3600)}:${parts.join(':')}` : parts.join(':');
}
export function size(bytes) {
  const gb = bytes / 1024 ** 3;
  if (gb >= 100) return `${gb.toFixed(0)} GB`;
  return gb >= 0.1 ? `${gb.toFixed(1)} GB` : `${Math.max(bytes ? 1 : 0, Math.round(bytes / 1024 ** 2))} MB`;
}
export const fileName = (path) => String(path || '').split(/[\\/]/).pop();
export function options(items, selected) {
  return items
    .map(
      ([label, value]) =>
        `<option value="${esc(value)}"${String(value) === String(selected) ? ' selected' : ''}>${esc(t(label))}</option>`,
    )
    .join('');
}
// A row of buttons that acts like a select; `chosen` reads it.
export function segment(name, items, selected) {
  const buttons = items
    .map(
      ([label, value]) =>
        `<button type="button" data-value="${esc(value)}"${value === selected ? ' class="on" aria-pressed="true"' : ' aria-pressed="false"'}>${esc(t(label))}</button>`,
    )
    .join('');
  return `<span class="control"><span class="seg" data-segment="${esc(name)}">${buttons}</span></span>`;
}
export const chosen = (name) => $(`[data-segment="${name}"] .on`)?.dataset.value;
export function field(label, control, hint = '') {
  return `<div class="field"><div class="fl">${esc(t(label))}${hint ? `<small>${esc(t(hint))}</small>` : ''}</div>${control}</div>`;
}
export function dialog(title, body, submitLabel, submit, description = '', { wide = false, other = null } = {}) {
  $('#dialog .sheet')?.classList.toggle('wide', wide);
  $('#dialogTitle').textContent = t(title);
  $('#dialogDescription').textContent = description ? t(description) : '';
  $('#dialogBody').innerHTML = body;
  $('#dialogBody').onchange = null;
  $('#dialogSubmit').textContent = t(submitLabel);
  $('#dialogSubmit').hidden = !submit;
  $('#dialog footer [data-close]').textContent = t(submit ? '取消' : '知道了');
  $('#dialogOther').textContent = other ? t(other.label) : '';
  $('#dialogOther').hidden = !other;
  const buttons = [$('#dialogOther'), $('#dialogSubmit')];
  const finish = (action) =>
    guard(async () => {
      for (const button of buttons) button.disabled = true;
      try {
        await action();
        $('#dialog').classList.remove('on');
      } finally {
        for (const button of buttons) button.disabled = false;
      }
    });
  $('#dialogSubmit').onclick = finish(submit);
  $('#dialogOther').onclick = finish(other?.run);
  $('#dialog').classList.add('on');
  localize($('#dialog'));
}
export async function chooseFile(accept = '') {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = accept;
    input.addEventListener(
      'change',
      () => {
        resolve(input.files[0] || null);
        input.remove();
      },
      { once: true },
    );
    input.addEventListener(
      'cancel',
      () => {
        resolve(null);
        input.remove();
      },
      { once: true },
    );
    input.hidden = true;
    document.body.append(input);
    input.click();
  });
}
export function taskHTML(task, name = '') {
  const active = isActive(task);
  const failed = task.status === 'failed';
  const ratio = task.total > 0 ? Math.min(100, (task.current / task.total) * 100) : 0;
  const hint = failed && task.error_hint ? `<div class="faint">${esc(t(task.error_hint))}</div>` : '';
  const check = failed && task.error_code?.startsWith('DLL_') ? settingsLink(`${task.error}${task.error_hint}`) : '';
  const button = active
    ? `<button class="btn small" data-cancel="${esc(task.id)}">${t(task.kind === 'download' ? '暂停' : '停止')}</button>`
    : ['cancelled', 'failed', 'interrupted'].includes(task.status)
      ? `<button class="btn small" data-resume="${esc(task.id)}">${t('继续')}</button>`
      : '';
  const log = `task-log-${esc(task.id)}`;
  return `<div class="task"><div class="task-line"><span class="grow"><b>${esc([name, t(task.kind)].filter(Boolean).join(state.language === 'en' ? ', ' : '，'))}</b> <span class="${failed ? 'bad' : 'muted'}">${esc(t(task.status))}</span></span>${button}</div>${
    active ? `<div class="meter"><i style="width:${ratio}%"></i></div>` : ''
  }<div class="${failed ? 'bad' : 'muted'} task-text">${esc(t(task.error || task.message))}</div>${hint}${check}<details class="more" id="${log}"${
    document.getElementById(log)?.open ? ' open' : ''
  }><summary>${t('日志')}</summary><pre class="log">${esc(task.logs.join('\n'))}</pre></details></div>`;
}
export async function startTask(kind, extra = {}, project = true) {
  await flushSaves();
  const request = { kind, ...extra };
  if (project) {
    if (!state.project) throw new Error(t('请先新建或打开作品。'));
    request.project = state.project.manifest;
    request.revision = state.project.revision;
  }
  const task = await api('tasks/start', request);
  state.tasks.push(task);
  window.dispatchEvent(new Event('tasks-changed'));
  return task;
}
// Listening to a reference line is a task too, but nothing has to wait for it.
export const projectTask = () =>
  state.tasks.find(
    (task) => isActive(task) && !task.kind.startsWith('preview') && task.request.project === state.project?.manifest,
  );
export function projectBusy() {
  return Boolean(state.project && projectTask());
}
