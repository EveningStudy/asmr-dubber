import {
  $, $$, state, api, esc, t, size, options, field, dialog, taskHTML, startTask, guard, notice,
} from './session.js';

// Where each service hands out its key.
export const KEY_PAGES = {
  deepseek: 'https://platform.deepseek.com/api_keys',
  bailian: 'https://bailian.console.aliyun.com/',
  doubao: 'https://console.volcengine.com/ark',
  openai: 'https://platform.openai.com/api-keys',
  anthropic: 'https://platform.claude.com/settings/keys',
  gemini: 'https://aistudio.google.com/apikey',
  deepl: 'https://www.deepl.com/your-account/keys',
  google_translate: 'https://console.cloud.google.com/apis/credentials',
  microsoft_translate: 'https://portal.azure.com/',
};

export const keyLink = (id) =>
  KEY_PAGES[id] ? `<a class="btn" href="${KEY_PAGES[id]}" target="_blank" rel="noopener">${t('获取 Key')}</a>` : '';

function serviceLabel(id) {
  const [kind, name] = id.split(':');
  const choices = state.boot.parameters.find((item) => item.key === `${kind}_backend`)?.options || [];
  return choices.find(([, value]) => value === name)?.[0] || { replicate: 'Replicate', http: 'HTTP' }[name] || name;
}

// How the status text says that a key is stored here.
const SAVED = '以便携式明文保存';

function keyRow(kind, id, label, status) {
  const available = status.includes(SAVED);
  const name = `data-key-kind="${kind}"`;
  return `<div class="item"><span class="grow">${esc(t(label))}</span><span class="${available ? 'muted' : 'faint'}">${t(available ? '已填写' : '未填写')}</span><button class="btn" ${name} data-key-name="${id}">${t(available ? '更换' : '填写')}</button>${
    available ? `<button class="btn quiet" ${name} data-clear-key="${id}">${t('清除')}</button>` : keyLink(id)
  }</div>`;
}

export function renderKeys() {
  const { translation: providers } = state.boot.choices;
  const { keys } = state.boot;
  const current = state.boot.settings.translation_provider;
  const order = Object.keys(providers).filter((id) => id !== 'local_llm').sort((a, b) => Number(b === current) - Number(a === current));
  const services = Object.keys(keys.services).map((id) => keyRow('service', id, serviceLabel(id), keys.services[id]));
  const folded = (id, title, rows) => `<details class="more" id="${id}"${$(`#${id}`)?.open ? ' open' : ''}><summary>${t(title)}</summary>${rows}</details>`;
  const filled = (id) => id === current || keys.translation[id].includes(SAVED);
  const rows = (ids) => ids.map((id) => keyRow('translation', id, providers[id].label, keys.translation[id])).join('');
  $('#serviceKeys').innerHTML =
    `<div class="item"><h3 class="grow">API Key</h3><button class="btn" data-diagnostic="translation">${t('测试翻译')}</button></div>` +
    rows(order.filter(filled)) +
    folded('otherProviders', '其他翻译服务', rows(order.filter((id) => !filled(id)))) +
    folded('otherKeys', '识别、配音和人声分离', `${services.join('')}<div class="pair item"><button class="btn" data-diagnostic="asr">${t('测试识别')}</button><button class="btn" data-diagnostic="tts">${t('测试配音')}</button></div>`) +
    `<p class="stat">${t('Key 以明文保存在本机，不要把程序文件夹发给别人')}</p>`;
}

const CLEANUPS = [
  ['safe', '临时文件', ''],
  ['rebuild', '导出用的中间文件', '下次导出会重新计算'],
  ['separation', '人声分离结果', '下次做完全配音会重新分离'],
];

export async function refreshStorage() {
  const box = $('#storageView');
  if (!box.innerHTML) box.innerHTML = `<p class="muted">${t('正在统计…')}</p>`;
  const result = await api('storage/get');
  // Biggest first: users want to know where tens of gigabytes went.
  const places = [...(result.locations || [])].sort((a, b) => b.bytes - a.bytes);
  const total = places.reduce((sum, item) => sum + item.bytes, 0);
  const place = (item) =>
    `<div class="item"><div class="grow"><div title="${esc(t(item.hint))}">${esc(t(item.label))}</div><div class="d">${esc(item.path)}</div></div><span class="num muted">${size(item.bytes)}</span><button class="btn" data-open-storage="${esc(item.key)}"${item.exists ? '' : ' disabled'}>${t('打开文件夹')}</button></div>`;
  const cleanup = ([category, title, hint]) =>
    `<div class="item"><div class="grow">${t(title)}${hint ? `<div class="d">${t(hint)}</div>` : ''}</div><button class="btn" data-clean-category="${category}" data-clean-root="${esc(result.root)}">${t('清理')}</button></div>`;
  box.innerHTML = `<h3>${t('占用')} <span class="num muted">${size(total)}</span></h3>${places.map(place).join('')}<h3>${t('清理缓存')}</h3>${CLEANUPS.map(cleanup).join('')}`;
}

async function cleanDialog(root, category) {
  const plan = await api('storage/scan', { root, categories: [category] });
  if (!plan.projects.length) {
    notice([t('没有可以清理的文件'), ...plan.skipped].join('\n'));
    return;
  }
  const rows = plan.projects.map(
    (project) =>
      `<div class="item"><input type="checkbox" class="clean-project" value="${esc(project.path)}" checked aria-label="${esc(project.label || project.path)}"><details class="more grow"><summary>${esc(project.label || project.path)}</summary><pre class="log">${esc(Object.keys(project.files).join('\n'))}</pre></details></div>`,
  );
  dialog(
    '清理缓存',
    `<p class="muted">${t('作品、配音和成品不会动')}</p>${rows.join('')}${plan.skipped.length ? `<p class="stat">${esc(plan.skipped.join('\n'))}</p>` : ''}`,
    '清理',
    async () => {
      const selected = $$('.clean-project:checked').map((input) => input.value);
      const result = await api('storage/clean', { plan, selected, confirmed: true });
      notice([t('已清理 {size}', { size: size(result.removed) }), ...result.skipped].join('\n'));
      await refreshStorage();
    },
  );
}

export function renderDiagnosticTasks() {
  const box = $('#diagnosticTasks');
  if (!box) return;
  const selected = $('#healthBackend')?.value;
  const tasks = state.tasks.filter((task) => ['health', 'repair'].includes(task.kind) && task.request.backend === selected).slice(-1);
  box.innerHTML = tasks
    .map((task) => (task.result?.message ? `<pre class="log">${esc(t(task.result.message))}</pre>` : taskHTML(task)))
    .join('');
}

export async function refreshLogs() {
  const result = await api('logs/get');
  const backends = Object.entries(state.boot.health_backends).map(([id, label]) => [label, id]);
  const chosen = $('#healthBackend')?.value || state.tasks.findLast((task) => ['health', 'repair'].includes(task.kind))?.request.backend || backends[0]?.[1];
  $('#logsView').innerHTML =
    `<div class="item"><span class="grow">${t('运行环境')}</span><select id="healthBackend" aria-label="${t('模型')}">${options(backends, chosen)}</select><button class="btn" id="checkHealth">${t('检查')}</button><button class="btn" data-repair="backend">${t('修复')}</button></div>` +
    `<div class="item"><div class="grow">${t('微软 VC++ 运行库')}<div class="d">${t('从微软官网下载，可能会请求管理员权限')}</div></div><button class="btn" data-repair="vc">${t('修复')}</button></div>` +
    `<div class="item"><div class="grow">${t('日志')}<div class="d">${t('不含 Key，但有本机路径')}</div></div><a class="btn" download="ASMR-Dubber.log.txt" href="${esc(result.url)}">${t('导出')}</a></div>` +
    `<div id="diagnosticTasks"></div><h3>${t('最近日志')}</h3><pre class="log">${esc(result.text)}</pre>`;
  renderDiagnosticTasks();
  $('#healthBackend').onchange = renderDiagnosticTasks;
  $('#checkHealth').onclick = guard(() => startTask('health', { backend: $('#healthBackend').value }, false));
}

function keyDialog({ keyKind: kind, keyName: name }) {
  dialog(
    '填写 API Key',
    field('API Key', '<span class="control"><input type="password" id="newKey" autocomplete="off"></span>'),
    '保存',
    async () => {
      await api('settings/key', { kind, name, value: $('#newKey').value });
      $('#newKey').value = '';
      state.boot.keys = await api('settings/keys');
      renderKeys();
    },
  );
  $('#newKey').focus();
}

export function initializeSettings() {
  document.addEventListener(
    'click',
    guard(async (event) => {
      const key = event.target.closest('[data-key-name]');
      if (key) {
        keyDialog(key.dataset);
        return;
      }
      const place = event.target.closest('[data-open-storage]');
      if (place) {
        await api('storage/open', { key: place.dataset.openStorage });
        return;
      }
      const clear = event.target.closest('[data-clear-key]');
      if (clear) {
        await api('settings/key', { kind: clear.dataset.keyKind, name: clear.dataset.clearKey, clear: true });
        state.boot.keys = await api('settings/keys');
        renderKeys();
        return;
      }
      const diagnostic = event.target.closest('[data-diagnostic]');
      if (diagnostic) {
        await startTask('diagnostic', { service: diagnostic.dataset.diagnostic }, false);
        notice(t('测试中…'));
        return;
      }
      const repair = event.target.closest('[data-repair]');
      if (repair) {
        await startTask('repair', { backend: $('#healthBackend').value, action: repair.dataset.repair }, false);
        return;
      }
      const clean = event.target.closest('[data-clean-category]');
      if (clean) await cleanDialog(clean.dataset.cleanRoot, clean.dataset.cleanCategory);
    }),
  );
}
