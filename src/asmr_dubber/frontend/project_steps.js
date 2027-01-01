import { $, $$, state, api, esc, t, guard, dialog, field, isActive, projectTask, startTask, settingsLink } from './session.js';
import { isSilent, textOf } from './project_review.js';
import { recoveryButton } from './recovery.js';
import { durationText, progressOf, remainingSeconds, stageOf } from './task_panel.js';

const QUIET = ['preview_reference', 'preview_edge', 'diagnostic', 'health'];
const STEP_OF = { analyze: 1, import: 1, translate: 2, revise_translations: 2, synthesize: 3, export: 4 };

// Sound effects and disabled lines are not work to be done.
export function countsOf(project) {
  const lines = project.sentences.filter((s) => s.enabled && !isSilent(s));
  const voiced = lines.filter((s) => s.chinese_audio_enabled !== false);
  return {
    sentences: project.sentences.length,
    lines: lines.length,
    translated: lines.filter(textOf).length,
    toDub: voiced.length,
    dubbed: voiced.filter((s) => s.tts_file).length,
    dubbable: voiced.filter((s) => textOf(s) && !s.tts_file).length,
  };
}

// What the main button does: the first step that is not finished, or the export on its own page.
export function nextStep(project, counts, step) {
  if (!counts.sentences) return { kind: 'analyze', label: t('识别') };
  if (step === 4) return { kind: 'export', label: t('导出') };
  if (counts.translated < counts.lines)
    return { kind: 'translate', label: counts.translated ? t('翻译剩余 {count} 句', { count: counts.lines - counts.translated }) : t('翻译') };
  if (project.settings.export_audio && counts.dubbable)
    return { kind: 'synthesize', label: counts.dubbed ? t('配音剩余 {count} 句', { count: counts.dubbable }) : t('配音') };
  return { kind: 'export', label: t('导出') };
}

const workName = (task) => task.request.project?.split(/[\\/]/).at(-2)?.replace(/_\d{8}T\d{6}Z(_\d+)?$/, '') || t(task.kind);

function renderAction(project, counts) {
  const running = projectTask();
  const other = running ? null : state.tasks.find((task) => isActive(task) && !QUIET.includes(task.kind));
  const button = $('#mainAction');
  const quiet = running && QUIET.includes(running.kind);
  const step = nextStep(project, counts, state.step);
  button.dataset.run = step.kind;
  button.classList.toggle('primary', !running || quiet);
  if (running && !quiet) {
    button.textContent = t(running.status === 'cancelling' ? '正在停止' : '停止');
    button.dataset.cancel = running.id;
  } else {
    button.textContent = step.label;
    delete button.dataset.cancel;
  }
  button.disabled = Boolean(other) || running?.status === 'cancelling';
  $('#mainMore').hidden = Boolean(running && !quiet);
  $('#mainMore').disabled = Boolean(other);
  const task = quiet ? null : running || other;
  const progress = task ? progressOf(task) : { text: '', ratio: null };
  const left = task ? remainingSeconds(task) : null;
  const comma = state.language === 'en' ? ', ' : '，';
  $('#projectProgress').textContent = [other && workName(other), progress.text, running && left !== null && t('还要 {time}', { time: durationText(left) })]
    .filter(Boolean)
    .join(comma);
  $('#projectProgress').title = task ? t(task.message || '') : '';
  $('#projectBar').hidden = !running || quiet;
  $('#projectBar i').style.width = `${(progress.ratio || 0) * 100}%`;
}

function latestTask(project) {
  const own = state.tasks.filter((task) => task.request.project === project.manifest && !QUIET.includes(task.kind));
  return own.sort((a, b) => b.started_at - a.started_at)[0];
}

function errorParts(task) {
  const error = task.error || '';
  const hint = task.error_hint || '';
  // The hint only repeats an error that already says where to go.
  const lines = [error, settingsLink(error) ? '' : hint].filter(Boolean);
  return [lines.map((text) => t(text)).join('\n'), settingsLink(`${error}${hint}`)];
}

function renderError(project) {
  const box = $('#projectError');
  const task = latestTask(project);
  const stopped = task && !task.hidden && ['failed', 'interrupted'].includes(task.status);
  box.hidden = !stopped;
  if (!stopped) return;
  const [reason, link] = errorParts(task);
  const html = task.issues?.length ? recoveryButton(task) :
    task.status === 'interrupted'
      ? `<span class="grow">${t('{step}没有做完', { step: t(stageOf(task)) })}</span><button type="button" class="btn small" data-resume="${esc(task.id)}">${t('继续')}</button>`
      : `<span class="grow">${esc(reason)}</span>${link}<button type="button" class="btn small" data-project-log>${t('日志')}</button><button type="button" class="btn small" data-resume="${esc(task.id)}">${t('重试')}</button>`;
  box.innerHTML = `${html}<button type="button" class="btn quiet small" data-dismiss-error="${esc(task.id)}">${t('关闭')}</button>`;
}

export function refreshSteps() {
  const { project } = state;
  if (!project) return;
  const counts = countsOf(project);
  const share = (done, total) => (done === total ? String(total || '') : `${done} / ${total}`);
  const numbers = [
    counts.lines || '',
    counts.translated ? share(counts.translated, counts.lines) : '',
    counts.dubbed || (state.step === 3 && counts.toDub) ? share(counts.dubbed, counts.toDub) : '',
    '',
  ];
  $$('#steps .n').forEach((node, index) => (node.textContent = numbers[index]));
  renderAction(project, counts);
  renderError(project);
  const left = counts.lines - counts.translated;
  const remaining = $('#translateRemaining');
  remaining.hidden = !left;
  remaining.textContent = t('翻译剩余 {count} 句', { count: left });
  const dubbing = $('#synthesizeRemaining');
  dubbing.hidden = !counts.dubbable;
  dubbing.textContent = t('配音剩余 {count} 句', { count: counts.dubbable });
  $('#runAll').hidden = nextStep(project, counts, 1).kind === 'export';
  $('#exportProject').hidden = !counts.sentences;
  $('#analyzeButton').hidden = !counts.sentences;
  $('#translateAll').hidden = !counts.translated;
  $('#synthesizeAll').hidden = !counts.dubbed;
  $('#emptyRows').hidden = counts.sentences > 0 || Boolean(projectTask());
}

// A run over several steps brings its step to the front once, when it begins.
let followed = '';
export function followStage() {
  const task = projectTask();
  const stage = task && stageOf(task);
  const mark = task ? `${task.id}:${stage}` : '';
  if (mark === followed) return;
  followed = mark;
  if (STEP_OF[stage] && !task.request.sentence_ids?.length) window.dispatchEvent(new CustomEvent('set-step', { detail: STEP_OF[stage] }));
}

// Re-recognition replaces every sentence; translations and dubs cannot be recovered.
export function confirmAnalyze(project) {
  const kept = project.sentences.some((s) => textOf(s) || s.tts_file || s.review_locked);
  return !kept || window.confirm(t('重新识别会清空现有的译文、配音和手动修改，不能撤销。继续吗？'));
}

export function exportRequest() {
  const { export_audio: audio, export_subtitles: language } = state.project.settings;
  if (!audio && language === 'none') throw new Error(t('仅字幕时要选一种字幕'));
  return { audio, language };
}

export async function runStep(kind) {
  if (kind === 'analyze' && !confirmAnalyze(state.project)) return;
  if (kind !== 'export') return startTask(kind);
  const request = exportRequest();
  const missing = countsOf(state.project).dubbable;
  if (!request.audio || !missing) return startTask('export', request);
  dialog(
    t('还有 {count} 句没有配音', { count: missing }),
    `<p>${t('直接导出的话，这几句只有原声。')}</p>`,
    '配音并导出',
    () => startTask('auto', { until: 'export' }),
    '',
    { other: { label: '直接导出', run: () => startTask('export', { ...request, allow_missing: true }) } },
  );
}

function showLog() {
  const tasks = state.tasks.filter((task) => task.request.project === state.project.manifest && task.logs.length).slice(-5).reverse();
  const text = tasks.map((task) => `${t(task.kind)}，${t(task.status)}\n${task.logs.join('\n')}`).join('\n\n');
  dialog('日志', text ? `<pre class="log">${esc(text)}</pre>` : `<p class="muted">${t('还没有日志')}</p>`, '', null, '', { wide: true });
}

export function initializeSteps() {
  $('#mainAction').onclick = guard(async () => {
    // While something runs the button stops it; that click is handled with every other stop button.
    if (!$('#mainAction').dataset.cancel) await runStep($('#mainAction').dataset.run);
  });
  $('#runAll').onclick = guard(() => startTask('auto', { until: 'export' }));
  $('#exportProject').onclick = guard(() => runStep('export'));
  $('#synthesizeAll').onclick = guard(() =>
    dialog('全部重新配音', `<p>${t('现有的 {count} 句配音会被替换。', { count: countsOf(state.project).dubbed })}</p>`, '重新配音', () =>
      startTask('synthesize', { force: true, sentence_ids: state.project.sentences.filter((s) => s.enabled && !isSilent(s) && textOf(s)).map((s) => s.id) }),
    ),
  );
  $('#translateAll').onclick = guard(() => {
    const translated = state.project.sentences.filter(textOf);
    const edited = translated.filter((s) => s.review_locked).length;
    // With nothing but edited lines, leaving them out would leave nothing to do.
    const box = `<input type="checkbox" id="overwriteEdited"${edited === translated.length ? ' checked' : ''}>`;
    dialog(
      '全部重新翻译',
      `<p>${t('现有译文会先备份。配音要重做。')}</p>${edited ? field(t('手动改过的 {count} 句也重译', { count: edited }), box) : ''}`,
      '重新翻译',
      () => startTask('translate', { force: true, overwrite_edited: Boolean($('#overwriteEdited')?.checked) }),
    );
  });
  $('#showProjectLog').onclick = showLog;
  $('#projectError').addEventListener(
    'click',
    guard(async (event) => {
      if (event.target.closest('[data-project-log]')) showLog();
      const dismiss = event.target.closest('[data-dismiss-error]');
      if (!dismiss) return;
      await api('tasks/dismiss', { identifier: dismiss.dataset.dismissError });
      state.tasks.find((task) => task.id === dismiss.dataset.dismissError).hidden = true;
      refreshSteps();
    }),
  );
}
