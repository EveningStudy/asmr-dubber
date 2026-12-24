import { $, $$, state, api, esc, guard, t, isActive, taskHTML, size } from './session.js';
import { stageLabel } from './batch_view.js';

// Download progress restarts for every file, so an estimate from it would mislead.
const NO_ESTIMATE = ['download', 'import_models', 'update', 'repair', 'health', 'diagnostic'];
// The work's name from its folder, without the creation stamp.
const folderTitle = (manifest) => manifest?.split(/[\\/]/).at(-2)?.replace(/_\d{8}T\d{6}Z(_\d+)?$/, '') || '';
const QUIET = ['preview_reference', 'preview_edge'];
let usage = null, open = false;

// Work that stopped because the program or the computer was closed; the finished part is kept.
export function interruptedTasks(tasks) {
  const latest = new Map(tasks.map((task) => [task.resource, task]));
  return [...latest.values()].filter((task) => task.status === 'interrupted' && !task.hidden);
}

// Loading a model can take longer than the work itself, so the pace is measured between the
// first count seen in a step and the latest one, not from the start of the step.
const paces = new Map();

export function remainingSeconds(task, now = Date.now() / 1000) {
  const { current, total } = task;
  if (NO_ESTIMATE.includes(task.kind) || !(total > 0) || !(current > 0) || current >= total) return null;
  const key = `${task.id}:${task.plans?.[task.request?.project]?.stage || task.kind}:${total}`;
  const seen = paces.get(key);
  if (!seen || current < seen.last) {
    paces.set(key, { from: current, since: now, last: current });
    return null;
  }
  if (current > seen.last) Object.assign(seen, { last: current, at: now });
  // Too early in the run, the first counts say little about the rest.
  if (!seen.at || now - seen.since < 5) return null;
  const pace = (seen.at - seen.since) / (seen.last - seen.from);
  return Math.max(0, (total - current) * pace - (now - seen.at));
}

export function durationText(seconds) {
  if (seconds >= 3600) {
    const hours = Math.floor(seconds / 3600);
    return t('{hours} 小时 {minutes} 分钟', { hours, minutes: Math.round((seconds % 3600) / 60) });
  }
  if (seconds >= 90) return t('{minutes} 分钟', { minutes: Math.round(seconds / 60) });
  return t('{seconds} 秒', { seconds: Math.max(5, Math.round(seconds / 5) * 5) });
}

export const stageOf = (task) => (task.kind === 'auto' ? task.plans?.[task.request.project]?.stage : task.kind) || 'auto';

// "配音 57 / 184" where the steps are sentences, a percentage where they are not.
export function progressOf(task) {
  const stage = stageOf(task);
  const label = task.status === 'cancelling' ? t('正在停止') : t(stage === 'auto' ? '准备中' : stage);
  if (!(task.total > 0) || task.status === 'cancelling') return { text: label, ratio: null };
  const ratio = Math.min(1, task.current / task.total);
  const amount = stage === 'synthesize' && task.total > 1 ? `${task.current} / ${task.total}` : `${Math.round(ratio * 100)}%`;
  return { text: `${label} ${amount}`, ratio };
}


function statusText(active, stopped) {
  if (active) {
    const plan = Object.values(active.plans || {}).find((item) => item.status === 'running');
    const queue = active.kind === 'batch';
    const step = t(active.status === 'cancelling' ? '正在停止' : stageLabel(plan?.stage) || '处理中');
    const text = queue ? step : progressOf(active).text;
    return [queue ? plan?.work : folderTitle(active.request.project), text].filter(Boolean).join(state.language === 'en' ? ', ' : '，');
  }
  return stopped.length ? t('{count} 个任务没有做完', { count: stopped.length }) : '';
}

export function renderTaskPanel() {
  const active = state.tasks.filter((task) => isActive(task) && !QUIET.includes(task.kind));
  const stopped = interruptedTasks(state.tasks);
  const text = statusText(active[0], stopped);
  const resources = usage
    ? (usage.vram_total ? `<span class="num">${t('显存')} ${usage.vram_used.toFixed(1)} / ${Math.round(usage.vram_total)} GB</span>` : '') +
      `<span class="num">${t('磁盘剩余 {size}', { size: size(usage.disk_free) })}</span>`
    : '';
  const html = `${text ? `<button type="button" class="now" data-task-panel>${esc(text)}</button>` : '<span class="now"></span>'}${resources}`;
  $$('[data-status]').forEach((node) => {
    if (node.dataset.shown === html) return;
    node.dataset.shown = html;
    node.innerHTML = html;
  });
  const box = $('#taskPanel');
  open &&= active.length + stopped.length > 0;
  box.hidden = !open;
  if (!open) return;
  const dismiss = (task) => `<button class="btn small quiet" data-dismiss-task="${esc(task.id)}">${t('不用了')}</button>`;
  box.innerHTML =
    active.map((task) => taskHTML(task, folderTitle(task.request.project))).join('') +
    stopped.map((task) => taskHTML(task, folderTitle(task.request.project)).replace('</div>', `${dismiss(task)}</div>`)).join('');
}

export async function refreshUsage() {
  if (document.visibilityState === 'hidden' || !['home', 'settings'].includes(state.page)) return;
  try {
    usage = await api('system/usage');
  } catch {
    return;
  }
  renderTaskPanel();
}

export function initializeTaskPanel() {
  document.addEventListener(
    'click',
    guard(async (event) => {
      const dismiss = event.target.closest('[data-dismiss-task]');
      if (dismiss) {
        await api('tasks/dismiss', { identifier: dismiss.dataset.dismissTask });
        state.tasks = await api('tasks/list');
      } else if (event.target.closest('[data-task-panel]')) open = !open;
      else if (open && !event.target.closest('#taskPanel')) open = false;
      else return;
      renderTaskPanel();
    }),
  );
  refreshUsage();
  setInterval(refreshUsage, 10000);
}
