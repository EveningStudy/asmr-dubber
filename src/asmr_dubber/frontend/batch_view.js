import { state, isActive, esc, t, taskHTML } from './session.js';

const labels = {
  queued: '排队', running: '处理中', completed: '完成', failed: '失败', cancelled: '已停止',
  interrupted: '已中断', awaiting_reference: '等待选择参考音频', partial: '部分完成',
};
const tones = { queued: 'muted', completed: 'faint', failed: 'bad', partial: 'warn', awaiting_reference: 'warn' };

// The four steps a work goes through; the engine names the command it is running.
const STAGES = { create: '识别', analyze: '识别', translate: '翻译', synthesize: '配音', mix: '导出', subtitles: '导出', export: '导出' };
export const stageLabel = (stage) => STAGES[stage] || '';

export function statusOf(plan, active) {
  const recent = state.tasks.filter((task) => task.kind === 'batch').sort((a, b) => b.started_at - a.started_at);
  for (const task of recent) {
    if (task.started_at < (plan.saved_at || 0)) break;
    const entry = task.plans?.[plan.plan_id] || task.result?.outcomes?.[plan.plan_id];
    if (entry) {
      if (isActive(task) && task.reference?.plan_id === plan.plan_id) return { ...entry, status: 'awaiting_reference' };
      return { ...entry, task: task.id };
    }
    // A single-work retry lists only that work; the others keep their earlier outcome.
    if (task === active && !Object.keys(task.plans || {}).length) return { status: 'queued' };
    if (task.status === 'completed' && task.result?.plans?.includes(plan.plan_id)) return { status: 'completed' };
  }
  return { status: 'queued' };
}

// How far a running work is, from the sentences its projects already have.
function runningText(entry, items) {
  const label = t(stageLabel(entry.stage) || '处理中');
  const field = { translate: 'translated', synthesize: 'synthesized' }[entry.stage];
  const total = items.reduce((sum, item) => sum + (item.lines || 0), 0);
  if (!field || !total) return { text: label, ratio: null };
  const done = items.reduce((sum, item) => sum + (item[field] || 0), 0);
  return { text: `${label} ${done} / ${total}`, ratio: done / total };
}

export function planState(plan, active, items = []) {
  const entry = statusOf(plan, active);
  const status = entry.status || 'queued';
  if (status === 'running') return { ...entry, status, tone: '', ...runningText(entry, items) };
  const step = t(stageLabel(entry.stage));
  const reason = entry.error ? t(entry.error).split('\n')[0] : '';
  const failed = state.language === 'en' ? `${step} failed`.trim() : `${step}失败`;
  const text = status === 'failed' ? [failed, reason].filter(Boolean).join(state.language === 'en' ? ': ' : '，') : t(labels[status] || status);
  return { ...entry, status, tone: tones[status] || '', text, ratio: null };
}

// What the sentences that were left out mean for the finished work.
export function warningsHTML(entry) {
  return (entry.warnings || [])
    .map((warning) => {
      const head = t(
        warning.stage === 'translate' ? '{count} / {total} 句没有译文，只保留原文字幕' : '{count} / {total} 句没有配音，保留原声',
        { count: warning.count, total: warning.total },
      );
      const rows = (warning.items || [])
        .map((item) => `<li><b>${esc(item.id)}</b><span>${esc(item.reason || '')}</span></li>`)
        .join('');
      const track = warning.track ? `${esc(warning.track)} ` : '';
      return `<details class="more"><summary>${track}${esc(head)}</summary><ul>${rows}</ul></details>`;
    })
    .join('');
}

const outputButton = (path) => `<button class="btn small" data-batch-output="${esc(path)}">${t('打开文件夹')}</button>`;

// Everything about a work that does not fit in its line: the full error and what was left out.
export function planNote(entry) {
  if (!entry.error && !entry.warnings?.length) return '';
  const openProject = entry.project_json
    ? `<button class="btn small" data-open-batch-project="${esc(entry.project_json)}">${t('打开作品')}</button>`
    : '';
  return `<div class="problem result">${entry.error ? `<div>${esc(t(entry.error))}</div>` : ''}${warningsHTML(entry)}<div class="pair">${openProject}${outputButton(entry.output || '')}</div></div>`;
}

function historyRow(entry) {
  const finished = ['completed', 'partial'].includes(entry.status);
  return `<div class="item"><span class="grow clip">${esc(entry.work || '')}</span><span class="${tones[entry.status] || ''}">${t(labels[entry.status] || entry.status)}</span>${
    entry.output && finished ? outputButton(entry.output) : ''
  }</div>${finished ? warningsHTML(entry) : entry.error ? `<div class="problem">${esc(t(entry.error))}</div>` : ''}`;
}

export function renderHistory(history) {
  return [...history]
    .sort((a, b) => b.started_at - a.started_at)
    .map((task) => {
      const entries = Object.values(task.plans || task.result?.outcomes || {});
      const date = new Date(task.started_at * 1000).toLocaleString(state.language === 'en' ? 'en' : 'zh-CN');
      return `<div class="item"><b class="grow">${esc(date)}</b><button class="btn quiet small" data-dismiss-batch="${esc(task.id)}">${t('移除')}</button></div>${taskHTML(task)}${entries.map(historyRow).join('')}`;
    })
    .join('');
}
