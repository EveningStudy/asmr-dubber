import {
  $, state, api, esc, t, icon, isActive, clock, dialog, guard, notice, fileName, startTask,
} from './session.js';
import { popup } from './menu.js';
import { openProject } from './projects.js';
import { planState, planNote, stageLabel } from './batch_view.js';
import { workDialog, exportDiagnostics } from './batch.js';
import { requestNotifyPermission } from './notify.js';
import { progressOf } from './task_panel.js';

const CONTENT = {
  dubbing: '双语版', replacement: '完全配音', both: '两种都要', subtitles: '仅字幕', source_subtitles: '原声加字幕',
};
const expanded = new Set();
// What “start” will run, whatever the search box is showing.
export let waitingPlans = [];
let works = [], entries = new Map(), shown = { queue: '', recent: '' };

export async function refreshHome() {
  [works, state.queue] = await Promise.all([api('projects/list'), api('batch/list')]);
  renderWorks();
}

export function when(seconds) {
  const date = new Date(seconds * 1000);
  const days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(date).setHours(0, 0, 0, 0)) / 86400000);
  const locale = state.language === 'en' ? 'en' : 'zh-CN';
  if (days <= 0) return date.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit', hour12: false });
  if (days === 1) return t('昨天');
  const sameYear = date.getFullYear() === new Date().getFullYear();
  return date.toLocaleDateString(locale, sameYear ? { month: 'short', day: 'numeric' } : { year: 'numeric', month: 'short', day: 'numeric' });
}

const changedAt = (project) => Date.parse(project.updated_at || '') / 1000 || 0;
const latestTask = (project) =>
  state.tasks.filter((task) => task.request.project === project.manifest && !task.kind.startsWith('preview')).sort((a, b) => b.started_at - a.started_at)[0];

function stepText(project) {
  const { lines, translated, synthesized } = project;
  if (project.exported) return ['完成', 'faint'];
  if (!project.sentences) return ['未识别', 'muted'];
  if (synthesized && project.undubbed) return [`${t('配音')} ${synthesized} / ${lines}`, ''];
  if (synthesized) return ['配音完成', ''];
  if (translated === lines && lines) return ['翻译完成', ''];
  if (translated) return [`${t('翻译')} ${translated} / ${lines}`, ''];
  return ['识别完成', ''];
}

export function projectState(project) {
  if (project.error) return { text: t('无法读取'), tone: 'bad', title: project.error };
  const task = latestTask(project);
  if (task && isActive(task)) return { ...progressOf(task), running: true, task: task.id };
  if (task && ['failed', 'interrupted'].includes(task.status) && !task.hidden && task.updated_at + 5 > changedAt(project)) {
    const step = t(stageLabel(task.plans?.[project.manifest]?.stage || task.kind) || task.kind);
    if (task.status === 'interrupted') return { text: t('{step}中断', { step }), tone: 'warn', task: task.id, stopped: true };
    const reason = t(task.error || '').split('\n')[0];
    return { text: `${t('{step}失败', { step })}${state.language === 'en' ? ': ' : '，'}${reason}`, tone: 'bad', task: task.id, stopped: true };
  }
  const [text, tone] = stepText(project);
  if (project.problems && !text.includes(' / ')) return { text: t('{count} 句待检查', { count: project.problems }), tone: 'warn' };
  return { text: t(text), tone };
}

// One line per work: a queued folder with its files, or a single project.
function collect() {
  const groups = new Map(state.queue.map((plan) => [plan.plan_id, { key: plan.plan_id, plan, items: [] }]));
  const result = [...groups.values()];
  for (const project of works) {
    const key = project.plan || project.manifest;
    if (!groups.has(key)) {
      groups.set(key, { key, items: [] });
      result.push(groups.get(key));
    }
    groups.get(key).items.push(project);
  }
  return result;
}

function describe(entry) {
  const { plan, items } = entry;
  const first = items[0] || {};
  const count = Math.max(items.length, plan?.sources.length || 0);
  const language = first.source_language || plan?.sources[0]?.source_language;
  const seconds = !plan || items.length >= plan.sources.length ? items.reduce((sum, item) => sum + (item.duration || 0), 0) : 0;
  const single = !plan && items.length === 1 && !first.plan;
  return {
    title: single ? first.title : plan ? fileName(plan.folder) : first.work || first.title,
    sub: [language && t(language), count > 1 && t('{count} 个文件', { count }), seconds && clock(seconds)]
      .filter(Boolean)
      .join(state.language === 'en' ? ', ' : '，'),
    kind: t(CONTENT[plan?.edition.output_policy?.content || first.content] || ''),
    time: Math.max(0, ...items.map(changedAt)),
  };
}

function combined(items) {
  const states = items.map(projectState);
  return (
    states.find((item) => item.running) || states.find((item) => item.tone === 'bad') || states.find((item) => item.tone === 'warn') ||
    states.find((item) => item.tone !== 'faint') || states[0]
  );
}

function rowHTML({ key, title, sub, kind, status, time, child, open, attributes = '' }) {
  const twist = open === undefined ? '' : `<i class="twist${open ? ' open' : ''}"></i>`;
  const meter = status.ratio == null ? '' : `<div class="meter"><i style="width:${Math.min(100, status.ratio * 100)}%"></i></div>`;
  return `<div class="wk${child ? ' wk-child' : ''}" tabindex="0" data-row="${esc(key)}"${attributes}><div class="clip"><div class="nm clip">${twist}${esc(title)}</div>${
    sub ? `<div class="sub clip">${esc(sub)}</div>` : ''
  }</div><span class="kind muted">${esc(kind)}</span><div class="state-cell"><div class="clip ${status.tone || ''}" title="${esc(status.title || status.text)}">${esc(status.text)}</div>${meter}</div><span class="when num">${time ? esc(when(time)) : ''}</span>${
    child ? '<span></span>' : `<button class="btn quiet icon" data-row-menu="${esc(key)}" aria-label="${t('更多')}">${icon('more')}</button>`
  }</div>`;
}

function entryHTML(entry) {
  const many = entry.items.length > 1 || Boolean(entry.status.error || entry.status.warnings?.length);
  const open = many && expanded.has(entry.key);
  const attributes = entry.waiting ? ` draggable="${!entry.locked}" data-plan-row="${esc(entry.key)}" data-plan-status="${entry.status.status}"` : '';
  const children = open
    ? entry.items.map((item) =>
        rowHTML({ key: item.manifest, title: item.title, sub: '', kind: item.duration ? clock(item.duration) : '', status: projectState(item), time: 0, child: true }),
      )
    : [];
  return rowHTML({ ...entry, open: many ? open : undefined, attributes }) + children.join('') + (open ? planNote(entry.status) : '');
}

const activeBatch = () => state.tasks.find((task) => task.kind === 'batch' && isActive(task));

export function renderWorks() {
  if (!state.boot) return;
  const active = activeBatch();
  const needle = $('#workSearch').value.trim().toLowerCase();
  const all = collect()
    .map((entry) => {
      const queued = entry.plan && planState(entry.plan, active, entry.items);
      const finished = !queued || queued.status === 'completed';
      return {
        ...entry, ...describe(entry), locked: Boolean(active), waiting: !finished,
        status: finished && entry.items.length ? { ...queued, ...combined(entry.items) } : queued,
      };
    });
  waitingPlans = all.filter((entry) => entry.waiting).map((entry) => entry.key);
  const list = all.filter((entry) => [entry.title, ...entry.items.map((item) => item.title)].some((name) => name.toLowerCase().includes(needle)));
  entries = new Map(list.map((entry) => [entry.key, entry]));
  const recent = list.filter((entry) => !entry.waiting);
  recent.sort((a, b) => Number(Boolean(b.status.running)) - Number(Boolean(a.status.running)) || b.time - a.time);
  const html = { queue: list.filter((entry) => entry.waiting).map(entryHTML).join(''), recent: recent.map(entryHTML).join('') };
  // Unchanged rows keep their hover, focus and open menu while progress is polled.
  if (html.queue !== shown.queue) $('#batchQueue').innerHTML = html.queue;
  if (html.recent !== shown.recent) $('#recentProjects').innerHTML = html.recent;
  shown = html;
  $('#emptyWorks').hidden = list.length > 0 || Boolean(needle);
  const stop = $('#stopBatch');
  stop.hidden = !active;
  stop.dataset.cancel = active?.id || '';
  stop.disabled = active?.status === 'cancelling';
  stop.textContent = t(stop.disabled ? '正在停止' : '停止');
  $('#runBatch').hidden = Boolean(active) || !waitingPlans.length;
}

async function deleteEntry(entry) {
  const names = entry.items.length;
  dialog(
    t('删除“{name}”？', { name: entry.title }),
    `<p>${t(state.boot.windows ? '作品文件夹会移到回收站，里面导出的成品也在内。' : '作品文件夹会被永久删除，里面导出的成品也在内。')}</p>`,
    '删除',
    async () => {
      if (entry.plan) await api('batch/remove', { identifier: entry.key });
      for (const item of entry.items) {
        await api('projects/delete', { project: item.manifest });
        if (state.project?.manifest === item.manifest) state.project = null;
      }
      await refreshHome();
      if (!names) notice(t('已移出队列'));
    },
  );
}

async function moveUp(entry) {
  const order = state.queue.map((plan) => plan.plan_id);
  const index = order.indexOf(entry.key);
  [order[index - 1], order[index]] = [order[index], order[index - 1]];
  state.queue = await api('batch/reorder', { order });
  renderWorks();
}

function menuOf(entry) {
  const { plan, items, status, locked } = entry;
  const retry = plan && ['failed', 'partial', 'cancelled', 'interrupted'].includes(status.status);
  const start = async () => {
    // Only this work runs again; its finished stages are kept by the engine.
    requestNotifyPermission();
    await startTask('batch', { plan: entry.key }, false);
  };
  const exported = items.find((item) => item.exported);
  return [
    status.stopped && [t('继续'), () => api('tasks/resume', { identifier: status.task }).then(() => window.dispatchEvent(new Event('tasks-resumed')))],
    entry.waiting && !locked && [t(retry ? '重试' : '只处理这一个'), start],
    plan && !locked && [t('修改'), () => workDialog(entry.key)],
    entry.waiting && !locked && state.queue[0]?.plan_id !== entry.key && [t('上移'), () => moveUp(entry)],
    plan && items.some((item) => item.exported) && [t('打开成品文件夹'), () => api('batch/open', { path: plan.output_root })],
    !plan && exported && [t('打开成品文件夹'), () => api('projects/open', { project: exported.manifest, output: true })],
    items.length === 1 && [t('打开作品文件夹'), () => api('projects/open', { project: items[0].manifest })],
    plan && ['failed', 'partial'].includes(status.status) && [t('导出诊断包'), () => exportDiagnostics(entry.key)],
    plan && !locked && [t('移出队列'), () => api('batch/remove', { identifier: entry.key }).then(refreshHome)],
    items.length > 0 && null,
    items.length > 0 && [t('删除'), () => deleteEntry(entry), { danger: true, disabled: Boolean(status.running || status.status === 'running') }],
  ].filter((item) => item === null || item);
}

async function openRow(key) {
  const entry = entries.get(key);
  if (!entry) return openProject(key);
  if (entry.items.length > 1 || entry.status.error || entry.status.warnings?.length) {
    if (!expanded.delete(key)) expanded.add(key);
    renderWorks();
    return undefined;
  }
  if (entry.items.length) return entry.items[0].error ? notice(entry.items[0].error, true) : openProject(entry.items[0].manifest);
  return entry.locked ? undefined : workDialog(key);
}

export function initializeWorks() {
  $('#workSearch').oninput = renderWorks;
  const list = $('#works');
  list.addEventListener(
    'click',
    guard(async (event) => {
      const menu = event.target.closest('[data-row-menu]');
      if (menu) return popup(menu, menuOf(entries.get(menu.dataset.rowMenu)));
      if (event.target.closest('button, a, summary, .problem')) return undefined;
      const row = event.target.closest('[data-row]');
      return row ? openRow(row.dataset.row) : undefined;
    }),
  );
  list.addEventListener('contextmenu', (event) => {
    const row = event.target.closest('[data-row]:not(.wk-child)');
    if (!row) return;
    event.preventDefault();
    popup(row.querySelector('[data-row-menu]'), menuOf(entries.get(row.dataset.row)));
  });
  list.addEventListener(
    'keydown',
    guard(async (event) => {
      const row = event.target;
      if (!row.matches('[data-row]')) return;
      if (event.key === 'Enter') await openRow(row.dataset.row);
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
      event.preventDefault();
      const rows = [...list.querySelectorAll('[data-row]')];
      rows[rows.indexOf(row) + (event.key === 'ArrowDown' ? 1 : -1)]?.focus();
    }),
  );
}
