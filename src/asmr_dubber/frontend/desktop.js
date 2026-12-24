import { state, t, isActive } from './session.js';

// The Windows app shows this page in its own window and listens to these messages.
const host = typeof window !== 'undefined' ? window.chrome?.webview : null;
let published = '';

export const inAppWindow = () => Boolean(host);

export function postToWindow(message) {
  host?.postMessage(JSON.stringify(message));
}

// Dropped files carry no path in a page; the window looks the paths up and answers.
export function postFilesToWindow(files) {
  return new Promise((resolve) => {
    host.addEventListener('message', (event) => resolve(JSON.parse(event.data)), { once: true });
    host.postMessageWithAdditionalObjects(JSON.stringify({ type: 'drop' }), files);
  });
}

export function taskProgress(tasks) {
  const active = tasks.filter(isActive);
  // The longest-running job is the one people wait for; short side jobs must not hide it.
  const main = active.reduce((a, b) => (a && a.started_at <= b.started_at ? a : b), null);
  const percent = main?.total > 0 ? Math.min(100, Math.floor((main.current / main.total) * 100)) : null;
  return { active: active.length, percent, kind: main ? main.kind : '' };
}

export function publishProgress() {
  const progress = taskProgress(state.tasks);
  const label = progress.active
    ? `${progress.percent === null ? '' : `${progress.percent}% · `}${t(progress.kind)} · `
    : '';
  const message = JSON.stringify({ type: 'progress', ...progress, language: state.language, label });
  if (message === published) return;
  published = message;
  document.title = `${label}ASMR Dubber`;
  host?.postMessage(message);
}

export function notifyInWindow(title, body, error = false) {
  if (!host) return false;
  postToWindow({ type: 'notify', title, body, error });
  return true;
}

export function applyTheme() {
  const wanted = state.boot.settings.ui_theme;
  const dark = wanted === 'dark' || (wanted === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  postToWindow({ type: 'theme', dark });
  window.dispatchEvent(new Event('theme-changed'));
}

export function initializeTheme() {
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', applyTheme);
  applyTheme();
}
