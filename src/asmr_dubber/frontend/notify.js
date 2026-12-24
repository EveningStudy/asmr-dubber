import { state, t } from './session.js';
import { inAppWindow, notifyInWindow } from './desktop.js';

const supported = () => typeof window !== 'undefined' && 'Notification' in window;
const wanted = () => state.boot?.settings.ui_notifications !== false;

// Ask once, from a click (browsers refuse otherwise).  A refusal is final: no prompt, no nag.
export function requestNotifyPermission() {
  if (!wanted() || inAppWindow() || !supported() || Notification.permission !== 'default') return;
  try {
    const pending = Notification.requestPermission();
    if (pending && pending.catch) pending.catch(() => {});
  } catch {
    // Some browsers only accept a callback form; the permission simply stays undecided.
  }
}

export function batchSummary(task) {
  const entries = Object.values(task.plans || task.result?.outcomes || {});
  const count = (status) => entries.filter((entry) => entry.status === status).length;
  return { done: count('completed'), partial: count('partial'), failed: count('failed'), total: entries.length };
}

export function notifyBatchFinished(task) {
  if (!wanted() || (!inAppWindow() && (!supported() || Notification.permission !== 'granted'))) return;
  const values = batchSummary(task);
  const parts = [
    ['完成 {done}', values.done],
    ['部分完成 {partial}', values.partial],
    ['失败 {failed}', values.failed],
  ];
  const body = parts.filter(([, count]) => count).map(([text]) => t(text, values)).join(state.language === 'en' ? ', ' : '，');
  const failed = task.status === 'failed' || values.failed > 0;
  const title = t(failed ? '队列处理结束，有失败' : '队列处理完成');
  if (notifyInWindow(title, body, failed)) return;
  try {
    new Notification(title, { body, tag: `batch-${task.id}` });
  } catch {
    // A notification the system declines is not worth interrupting the app for.
  }
}

// Long single jobs only notify through the app window, which stays quiet while it is in front.
const WORTH_NOTICE = ['auto', 'analyze', 'translate', 'synthesize', 'export', 'download', 'import_models', 'update'];
export function notifyTaskFinished(task) {
  if (!wanted() || !WORTH_NOTICE.includes(task.kind)) return;
  const failed = task.status === 'failed';
  const stage = task.plans?.[task.request.project]?.stage || task.kind;
  const name = task.request.project?.split(/[\\/]/).at(-2)?.replace(/_\d{8}T\d{6}Z(_\d+)?$/, '') || '';
  notifyInWindow(`${t(stage)} · ${t(task.status)}`, failed ? t(task.error || '操作失败') : name, failed);
}
