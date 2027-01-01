import { $, $$, state, api, t, localize, notice, guard, dialog, isActive, flushSaves, stopAllAudio, projectTask, OfflineError } from './session.js';
import { initializeMenus } from './menu.js';
import { recoveryFinished, showFailure } from './recovery.js';
import { initializeForms, renderForms } from './forms.js';
import { initializePresets } from './presets.js';
import { initializeProjects, openProject, projectTasksChanged, renderProject } from './projects.js';
import { resetEditorHistory } from './sentence_editor.js';
import { playClip } from './player.js';
import { initializeWorks, refreshHome } from './works.js';
import { finishCreation, initializeNewWork } from './new_work.js';
import { initializeBatch, renderBatch } from './batch.js';
import { initializeModels, refreshModels, renderModels } from './models.js';
import { initializeSettings, refreshLogs, refreshStorage, renderDiagnosticTasks, renderKeys } from './settings.js';
import { initializeUpdates, renderUpdate, updateFinished } from './updates.js';
import { initializeWizard, wizardTick } from './wizard.js';
import { initializeTaskPanel, refreshUsage, renderTaskPanel } from './task_panel.js';
import { notifyBatchFinished, notifyTaskFinished } from './notify.js';
import { applyTheme, inAppWindow, initializeTheme, postToWindow, publishProgress } from './desktop.js';
import { initializeResume, rememberView, reloadWhenIdle, restoreView } from './resume.js';

// Names of earlier pages, which the saved view and older links may still use.
const PLACES = { batch: ['home'], models: ['settings', 'models'] };
let leftFrom = 'home';

async function navigate(target, wantedTab) {
  const [page, tab = wantedTab] = PLACES[target] || [target];
  if (page === 'project' && !state.project) return;
  $('#dialog').classList.remove('on');
  if (state.page !== page) stopAllAudio();
  await flushSaves({ ignoreError: true });
  if (page === 'settings' && state.page !== 'settings') leftFrom = state.page;
  state.page = page;
  $$('.page').forEach((section) => section.classList.toggle('on', section.id === page));
  if (page === 'home') await refreshHome();
  if (page === 'settings') await setSettingsTab(tab || $('#setNav .on')?.dataset.set || 'general');
  refreshUsage();
  rememberView();
}

async function setSettingsTab(tab) {
  $$('#setNav [data-set]').forEach((button) => button.classList.toggle('on', button.dataset.set === tab));
  $$('.setview').forEach((view) => view.classList.toggle('on', view.dataset.setview === tab));
  rememberView();
  if (tab === 'models') await refreshModels();
  if (tab === 'storage') await refreshStorage();
  if (tab === 'logs') await refreshLogs();
}

function setStep(step) {
  state.step = Number(step);
  $$('#steps button').forEach((button) => button.classList.toggle('on', Number(button.dataset.step) === state.step));
  $$('.stepview').forEach((view) => view.classList.toggle('on', Number(view.dataset.view) === state.step));
  projectTasksChanged();
  rememberView();
}

function refreshTaskViews() {
  renderTaskPanel();
  publishProgress();
  wizardTick();
  renderUpdate();
  renderBatch();
  renderModels();
  renderDiagnosticTasks();
  projectTasksChanged();
}

function formatTaskErrorNotice(task) {
  const hint = task.error_hint ? `${t(task.error_hint)}\n` : '';
  const raw = String(task.error || t('操作失败'));
  const cap = 450;
  const body = raw.length > cap ? `${raw.slice(0, cap)}…\n${t('…（完整信息请看下方日志）')}` : raw;
  return `${hint}${body}`.trim();
}
let polling = false, pollingError = '', offline = false, taskPollVersion = 0, appStopped = false;
let refreshedAt = 0, refreshedMark = '';

const isOpenWork = (task) => Boolean(state.project && task.request.project === state.project.manifest);
async function reloadProject() {
  await flushSaves({ ignoreError: true });
  state.project = await api('projects/get', { project: state.project.manifest });
  $('#saveState').textContent = '';
  renderProject();
}

async function finishTask(task) {
  const failed = task.status === 'failed';
  if (task.status !== 'cancelled') {
    if (task.kind === 'batch') notifyBatchFinished(task);
    else notifyTaskFinished(task);
  }
  if (task.status === 'completed') {
    if (task.kind === 'preview_edge' && task.result?.url) await playClip(task.result.url).catch(() => {});
    if (task.kind === 'create') await finishCreation(task);
    if (task.kind === 'update') updateFinished(task);
    if (task.kind === 'diagnostic') notice(task.result?.message || t('可以使用'));
  }
  if (task.kind === 'preview_reference') return;
  if (isOpenWork(task) && task.kind !== 'create') {
    if (!failed) resetEditorHistory();
    await reloadProject();
    // A short export can end between two polls; its files are on the last step.
    if (task.status === 'completed' && task.kind === 'auto' && task.request.until === 'export') setStep(4);
  }
  if (['download', 'import_models'].includes(task.kind)) {
    await refreshModels();
    // A recommended model that is now there becomes the default for new works.
    state.boot = await api('bootstrap');
    window.dispatchEvent(new Event('settings-changed'));
  }
  if (['health', 'repair'].includes(task.kind)) {
    if (state.page === 'settings') await refreshLogs();
    if (task.kind === 'repair' || task.request.backend === 'parakeet_nemo') await refreshModels();
  }
  // The open work, the works list and the model list show their own failures in place.
  if (await recoveryFinished(task)) return;
  const shownInPlace = isOpenWork(task) || ['batch', 'download'].includes(task.kind);
  if (failed && !shownInPlace) notice(formatTaskErrorNotice(task), true, { sticky: true });
}

// Long steps save every few sentences; the page picks those up while they run.
async function followRunningWork() {
  const now = Date.now();
  if (now - refreshedAt < 4000) return;
  const active = state.tasks.find((task) => isActive(task) && !task.kind.startsWith('preview'));
  if (!active) return;
  // The queue counts works; the sentences done so far are in its message.
  const counter = active.kind === 'batch' ? /^\[\d+\/\d+\]/.exec(active.message)?.[0] : active.current;
  const step = Object.values(active.plans || {}).map((plan) => plan.stage).join();
  const mark = `${active.id}:${step}:${counter}`;
  if (mark === refreshedMark) return;
  refreshedAt = now;
  refreshedMark = mark;
  if (state.page === 'home') await refreshHome();
  const own = state.page === 'project' && projectTask();
  if (own && ['analyze', 'translate', 'synthesize', 'auto'].includes(own.kind)) await reloadProject();
}

async function pollTasks() {
  if (polling || !state.boot || appStopped) return;
  polling = true;
  let listed = false;
  try {
    const polled = await api('tasks/poll', { since: taskPollVersion });
    pollingError = '';
    if (offline) notice(t('已重新连接'));
    offline = false;
    if (await reloadWhenIdle()) return;
    if (!polled.changed) return;
    taskPollVersion = polled.version;
    state.tasks = polled.tasks;
    listed = true;
    let finished = false;
    for (const task of state.tasks) {
      const key = task.id + task.updated_at;
      if (isActive(task) || state.seenTasks.has(key)) continue;
      await finishTask(task);
      state.seenTasks.add(key);
      finished = true;
    }
    if (finished && state.page === 'home') await refreshHome();
    else await followRunningWork();
    refreshTaskViews();
  } catch (error) {
    if (listed) refreshTaskViews();
    const lost = error instanceof OfflineError;
    if (pollingError !== error.message) notice(error.message, true, { dedupe: true, sticky: lost });
    offline ||= lost;
    pollingError = error.message;
  } finally {
    polling = false;
  }
}
const pollNow = async () => {
  taskPollVersion = 0;
  await pollTasks();
};

async function quit() {
  await flushSaves({ ignoreError: true });
  if (inAppWindow()) {
    postToWindow({ type: 'quit' });
    return;
  }
  await api('app/shutdown');
  appStopped = true;
  notice(t('已退出，可以关掉这个标签页'), false, { sticky: true });
}

document.addEventListener(
  'click',
  guard(async (event) => {
    const { target } = event;
    const failed = target.closest('[data-recover]');
    if (failed) {
      const task = state.tasks.find((item) => item.id === failed.dataset.recover);
      if (task?.issues?.length) showFailure(task);
      return;
    }
    const go = target.closest('[data-go]');
    if (go) {
      if (go.dataset.check) $('#wizard').classList.remove('on');
      await navigate(go.dataset.go, go.dataset.set);
      if (go.dataset.check && state.page === 'settings') {
        $('#healthBackend').value = go.dataset.check;
        $('#checkHealth').click();
      }
      return;
    }
    const tab = target.closest('#setNav [data-set]');
    if (tab) { await setSettingsTab(tab.dataset.set); return; }
    const step = target.closest('[data-step]');
    if (step) { setStep(step.dataset.step); return; }
    const { cancel, resume } = target.closest('[data-cancel],[data-resume]')?.dataset || {};
    if (cancel) await api('tasks/cancel', { identifier: cancel });
    if (resume) await api('tasks/resume', { identifier: resume });
    if (cancel || resume) { await pollNow(); return; }
    if (target.id === 'quitApp') { await quit(); return; }
    if (target.closest('#leaveSettings')) { await navigate(leftFrom === 'project' && state.project ? 'project' : 'home'); return; }
    if (target.closest('[data-close]')) $('#dialog').classList.remove('on');
  }),
);
window.addEventListener('navigate', guard((event) => navigate(event.detail.page, event.detail.tab)));
window.addEventListener('set-step', (event) => setStep(event.detail));
window.addEventListener('tasks-resumed', guard(pollNow));
window.addEventListener('tasks-changed', refreshTaskViews);
window.addEventListener('session-renewed', () => (taskPollVersion = 0));
window.addEventListener('settings-changed', () => {
  state.language = state.boot.settings.ui_language;
  applyTheme();
  localize();
  renderForms();
  renderProject();
  renderKeys();
  renderBatch();
  renderModels();
  renderTaskPanel();
});
window.addEventListener('beforeunload', (event) => {
  if (state.saveError) {
    event.preventDefault();
    event.returnValue = '';
  }
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && $('#dialog').classList.contains('on') && !$('#dialogSubmit').disabled) $('#dialog').classList.remove('on');
});

async function boot() {
  state.boot = await api('bootstrap');
  state.tasks = state.boot.tasks;
  state.queue = state.boot.queue;
  state.language = state.boot.settings.ui_language;
  if ($('meta[name="asmr-program"]').content.startsWith('__')) {
    // An updated page answered by the previous version, which is still running.
    dialog('新版本已装好', `<p>${t('旧版本还在运行。请关掉它的黑色窗口，再重新打开 ASMR-Dubber.exe。')}</p>`, '', null);
    return;
  }
  state.tasks.forEach((task) => {
    if (!isActive(task)) state.seenTasks.add(task.id + task.updated_at);
  });
  $('#appVersion').textContent = state.boot.version;
  initializeTheme();
  initializeMenus();
  initializeForms();
  initializePresets();
  initializeProjects();
  initializeWorks();
  initializeNewWork();
  initializeBatch();
  initializeModels();
  initializeSettings();
  initializeUpdates();
  initializeTaskPanel();
  localize();
  renderForms();
  renderKeys();
  renderBatch();
  renderTaskPanel();
  publishProgress();
  await Promise.all([refreshHome(), refreshModels()]);
  initializeWizard();
  await restoreView({ openProject, navigate, setStep });
  initializeResume(pollTasks);
  setInterval(pollTasks, 1200);
}
boot().catch((error) => notice(error.message, true));
