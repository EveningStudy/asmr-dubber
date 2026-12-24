import { $, $$, state, isActive } from './session.js';

const KEY = 'asmr-view';
const PAGES = ['project', 'batch', 'models', 'settings'];
const STEPS = { analyze: 1, translate: 2, revise_translations: 2, synthesize: 3, export: 4 };
let restoring = false, stale = false, lastKey = 0;

// Kept per tab: a reload, a tab the browser discarded or a crashed page returns to this place.
export function rememberView() {
  if (restoring) return;
  const view = { page: state.page, step: state.step };
  if (state.page === 'project') {
    view.project = state.project?.manifest;
    view.sentence = $('#rows tr.sel')?.dataset.sentence || '';
  }
  if (state.page === 'settings') view.tab = $('#setNav button.on')?.dataset.set;
  try {
    sessionStorage.setItem(KEY, JSON.stringify(view));
  } catch {
    // Without storage the page simply starts at the works list.
  }
}

function savedView() {
  try {
    const view = JSON.parse(sessionStorage.getItem(KEY));
    return view && typeof view === 'object' ? view : null;
  } catch {
    return null;
  }
}

// A page opened while work is running shows that work instead of the works list.
export function runningView(tasks) {
  const task = tasks.find((item) => isActive(item) && (item.request.project || item.kind === 'batch'));
  if (!task) return null;
  if (task.kind === 'batch') return { page: 'batch' };
  const { project } = task.request;
  return { page: 'project', project, step: STEPS[task.plans?.[project]?.stage || task.kind] || 1 };
}

export async function restoreView({ openProject, navigate, setStep }) {
  const view = savedView() || runningView(state.tasks);
  if (!view || !PAGES.includes(view.page)) return;
  restoring = true;
  try {
    if (view.page !== 'project') {
      await navigate(view.page, view.tab);
    } else if (view.project) {
      await openProject(view.project);
      if ([1, 2, 3, 4].includes(view.step)) setStep(view.step);
      if (view.sentence && state.project.sentences[0]?.id !== view.sentence)
        window.dispatchEvent(new CustomEvent('locate-sentence', { detail: view.sentence }));
    }
  } catch {
    // The project was moved or deleted meanwhile; the works list is the right place then.
    state.project = null;
    await navigate('home');
  } finally {
    restoring = false;
    rememberView();
  }
}

export function markStale() {
  stale = true;
}

// After a restart the media links and possibly the program version changed, so the page loads
// itself again, but never while someone is typing, a dialog is open or an edit is unsaved.
export async function reloadWhenIdle() {
  if (!stale || state.saveError || Date.now() - lastKey < 3000) return false;
  if ($$('.mask.on').length) return false;
  document.activeElement?.blur?.();
  await Promise.resolve();
  await state.saveChain;
  if (state.saveError) return false;
  rememberView();
  stale = false;
  window.location.reload();
  return true;
}

export function initializeResume(refresh) {
  document.addEventListener('keydown', () => { lastKey = Date.now(); }, true);
  window.addEventListener('session-renewed', markStale);
  window.addEventListener('pagehide', rememberView);
  document.addEventListener('visibilitychange', () => {
    // Browsers slow timers down in hidden tabs, so progress is fetched as soon as it is visible.
    if (document.visibilityState === 'visible') refresh();
    else rememberView();
  });
}
