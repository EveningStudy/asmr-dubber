import { $, $$, state, api, esc, t, size, isActive, dialog, startTask, taskHTML, guard, settingsLink } from './session.js';
import { renderTaskPanel } from './task_panel.js';
import { issueTitle, showModelFailure } from './recovery.js';

const MISSING = ['missing', 'broken', 'partial'];
let catalog = null, shown = '';

export async function refreshModels() {
  catalog = await api('models/list');
  renderModels();
  window.dispatchEvent(new Event('models-refreshed'));
}

const find = (id) => catalog?.items.find((item) => item.id === id);
export const problemText = (entry) => entry.issues?.length ? issueTitle(entry.issues) : entry.detail;
export function modelWarning(id) {
  const entry = find(id);
  if (entry && modelState(id) === 'missing') return `<p class="stat warn">${t('识别模型还没有下载')} ${modelAction(entry)}</p>`;
  return entry?.state === 'blocked' ? `<p class="stat warn">${esc(t(problemText(entry)))} ${modelAction(entry)}</p>` : '';
}
// "missing" for a model that has to be downloaded first, otherwise whatever is known.
export const modelState = (id) => (MISSING.includes(find(id)?.state) ? 'missing' : find(id)?.state || '');

const recommendedIds = () => catalog.recommended || [];
export function downloadOf(id) {
  return state.tasks.findLast(
    (task) => task.kind === 'download' && (task.request.model === id || (task.request.model === 'recommended' && recommendedIds().includes(id))),
  );
}

// The state and the one action of a model, shared with the first-run dialog.
export function modelAction(entry) {
  const task = downloadOf(entry.id);
  const id = esc(entry.id);
  if (task && isActive(task)) {
    const ratio = task.total > 0 ? Math.min(100, (task.current / task.total) * 100) : 0;
    return `<span class="grow"><span class="num">${Math.round(ratio)}%</span><div class="meter"><i style="width:${ratio}%"></i></div></span><button class="btn small" data-cancel="${esc(task.id)}">${t('暂停')}</button>`;
  }
  if (entry.state === 'ready') return `<span class="muted">${t('已安装')}</span>`;
  if (entry.state === 'blocked') return entry.issues?.length
    ? `<button type="button" class="btn small" data-recover-model="${id}">${t('查看解决办法')}</button>`
    : settingsLink(entry.detail);
  const stopped = task && ['failed', 'cancelled', 'interrupted'].includes(task.status);
  const busy = state.tasks.some((other) => isActive(other) && other.kind !== 'diagnostic');
  return `<button type="button" class="btn" data-download-model="${id}"${busy ? ' disabled' : ''}>${t(stopped ? '继续下载' : entry.state === 'broken' ? '修复' : '下载')}</button>`;
}

function rowHTML(entry) {
  const task = downloadOf(entry.id);
  const problem = entry.state === 'blocked' ? problemText(entry) : (task?.status === 'failed' && entry.state !== 'ready' ? task.error : '');
  const failed = problem ? `<div class="bad">${esc(t(problem))}</div>` : '';
  const needs = entry.vram_gb ? `${t('显存')} ${entry.vram_gb} GB` : '';
  const remove = ['ready', 'blocked'].includes(entry.state) ? `<button class="btn quiet small" data-remove-model="${esc(entry.id)}">${t('删除')}</button>` : '';
  return `<div class="modelrow"><div><div>${esc(t(entry.name).replace(/[（ (]*(推荐|recommended)[）)]$/, ''))}${entry.recommended ? `<span class="tag">${t('推荐')}</span>` : ''}</div><div class="d">${esc(t(entry.description))}${needs ? ` <span class="faint">${needs}</span>` : ''}</div>${failed}</div><span class="size num muted">${entry.disk_gb ? `${entry.disk_gb} GB` : ''}</span><div class="act">${remove}${modelAction(entry)}</div></div>`;
}

export function renderModels() {
  if (!catalog) return;
  const { gpu, vram_gb: vram } = catalog.hardware;
  $('#modelDevice').textContent = [
    `${gpu || t('没有 NVIDIA 显卡')}${vram ? ` ${vram.toFixed(0)} GB` : ''}`,
    t('磁盘剩余 {size}', { size: size(catalog.free_bytes) }),
    t('模型占用 {size}', { size: size(catalog.used_bytes) }),
  ].join(state.language === 'en' ? ', ' : '，');
  const groups = [...new Set(catalog.items.map((item) => item.group))];
  const html = groups
    .map((group) => `<h3>${esc(t(group))}</h3>${catalog.items.filter((item) => item.group === group).map(rowHTML).join('')}`)
    .join('');
  if (html !== shown) $('#modelGroups').innerHTML = shown = html;
  const busy = state.tasks.some((task) => isActive(task) && task.kind === 'download');
  const ready = recommendedIds().every((id) => find(id)?.state === 'ready');
  $('#starterBtn').hidden = !recommendedIds().length || ready;
  $('#starterBtn').disabled = busy;
  const tasks = state.tasks.filter((task) => ['import_models', 'repair'].includes(task.kind) && (isActive(task) || task.status === 'failed'));
  $('#modelTasks').innerHTML = tasks.slice(-2).map((task) => taskHTML(task)).join('');
}

function importDialog() {
  dialog(
    '导入离线模型包',
    `<p>${t('把模型包放进程序目录的 model-packs 文件夹，再点导入。')}</p><pre class="log">${esc(t(catalog.packs))}</pre><button class="btn" data-open-storage="model_packs">${t('打开文件夹')}</button>`,
    '导入',
    () => startTask('import_models', {}, false),
  );
}

async function removeModel(id) {
  const name = t(find(id)?.name || id);
  const heavy = ['indextts2', 'indextts2_5'].includes(id);
  dialog(
    t('删除“{name}”？', { name }),
    `<p>${t(heavy ? '它的运行环境（约 9 GB）也会一起删除，再用要重新下载。' : '再用要重新下载。')}</p>`,
    '删除',
    async () => {
      await api('models/remove', { model: id });
      await refreshModels();
    },
  );
}

async function download(id) {
  const prior = state.tasks.findLast(
    (task) => task.kind === 'download' && task.request.model === id && ['failed', 'cancelled', 'interrupted'].includes(task.status),
  );
  if (!prior) {
    await startTask('download', { model: id }, false);
    return;
  }
  await api('tasks/resume', { identifier: prior.id });
  window.dispatchEvent(new Event('tasks-resumed'));
}

export function initializeModels() {
  $('#starterBtn').onclick = guard(() => download('recommended'));
  $('#importModels').onclick = importDialog;
  document.addEventListener(
    'click',
    guard(async (event) => {
      const wanted = event.target.closest('[data-download-model]');
      const repair = event.target.closest('[data-recover-model]');
      if (repair) {
        const entry = find(repair.dataset.recoverModel);
        if (entry?.issues?.length) showModelFailure(entry);
        return;
      }
      if (wanted) {
        $$('[data-download-model]').forEach((button) => (button.disabled = true));
        await download(wanted.dataset.downloadModel);
        renderTaskPanel();
        return;
      }
      const remove = event.target.closest('[data-remove-model]');
      if (remove) await removeModel(remove.dataset.removeModel);
    }),
  );
}
