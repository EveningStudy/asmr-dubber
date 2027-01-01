import { $, state, api, esc, t, isActive, options, field, dialog, startTask, guard, notice, localize } from './session.js';
import { saveParameters } from './forms.js';
import { renderKeys, keyLink } from './settings.js';
import { modelAction, problemText } from './models.js';

let recommendation = null, catalog = null, signature = '', testTaskId = '', testError = '';

const isOpen = () => $('#wizard').classList.contains('on');
const item = (id) => catalog?.items.find((entry) => entry.id === id);

async function load() {
  [recommendation, catalog] = await Promise.all([api('onboarding/recommendation'), api('models/list')]);
}

export async function openWizard() {
  testTaskId = testError = '';
  // Hardware and model detection takes a few seconds; never show an empty sheet.
  $('#wizardBody').innerHTML = `<p class="muted">${t('正在检查这台电脑…')}</p>`;
  $('#wizard').classList.add('on');
  localize($('#wizard'));
  await load();
  $('#wizardBody').innerHTML = `<div id="wizardModels"></div>${serviceHTML()}`;
  renderWizard();
}

async function finish() {
  if ($('#wizardKey')?.value) await saveKey();
  await saveParameters({ onboarding_completed: true, asr_upgrade_prompt_dismissed: true }, 'def');
  $('#wizard').classList.remove('on');
}

function modelLine(label, id, note) {
  const entry = item(id);
  if (entry?.state === 'blocked') note = problemText(entry);
  const name = entry ? `${esc(t(entry.name))} <span class="faint">${entry.disk_gb ? `${entry.disk_gb} GB` : ''}</span>` : 'Edge TTS';
  return `<div class="modelrow"><span class="fl">${t(label)}</span><span>${name}${note ? `<div class="d">${esc(t(note))}</div>` : ''}</span><div class="act">${entry ? modelAction(entry) : `<span class="muted">${t('已内置')}</span>`}</div></div>`;
}

function modelsHTML() {
  const { asr, tts } = recommendation;
  return (
    modelLine('识别模型', asr.id, '') +
    modelLine('配音模型', tts.id, tts.id ? '' : '显卡带不动本机配音，改用在线语音') +
    (tts.id ? modelLine('配音检查', 'dub_check', '配完每句回听一遍，读错的自动重配') : '')
  );
}

function serviceHTML() {
  const { translation: providers } = state.boot.choices;
  const { settings, keys } = state.boot;
  const current = settings.translation_provider;
  const choices = Object.entries(providers).map(([id, provider]) => [provider.label, id]);
  return (
    field('下载来源', `<span class="control"><select id="wizardSource">${options([['国内镜像', 'modelscope'], ['海外源', 'original']], settings.download_source)}</select></span>`) +
    field('翻译服务', `<span class="control"><select id="wizardProvider">${options(choices, current)}</select></span>`) +
    '<div id="wizardLocal"></div>' +
    `<div id="wizardOnline">${field('API Key', `<span class="control"><input type="password" id="wizardKey" autocomplete="off" placeholder="${keys.translation_available?.[current] ? t('已填写') : ''}"><button class="btn" id="wizardTest">${t('测试')}</button><span id="wizardKeyLink">${keyLink(current)}</span></span>`)}</div>` +
    '<div class="result-line" id="wizardResult" role="status"></div>' +
    field('作品文件夹', `<span class="control"><input type="text" id="wizardFolder" value="${esc(settings.projects_root)}" placeholder="${esc(state.boot.default_projects_root)}"><button class="btn" id="wizardPick">${t('更改')}</button></span>`)
  );
}

function testResult() {
  if (testError) return [testError, 'bad'];
  const task = state.tasks.find((entry) => entry.id === testTaskId);
  if (!task) return ['', ''];
  if (isActive(task)) return [t('测试中…'), 'muted'];
  return task.status === 'completed' ? [t('可以使用'), 'ok'] : [t(task.error || task.message || '测试失败'), 'bad'];
}

export function renderWizard() {
  if (!isOpen() || !catalog || !$('#wizardModels')) return;
  // Only the parts that change on their own; typed text below stays as it is.
  $('#wizardModels').innerHTML = modelsHTML();
  const local = $('#wizardProvider').value === 'local_llm';
  $('#wizardLocal').innerHTML = local ? modelLine('翻译模型', state.boot.settings.translation_model, '') : '';
  $('#wizardOnline').hidden = local;
  const [text, tone] = testResult();
  $('#wizardResult').textContent = text;
  $('#wizardResult').className = `result-line ${tone}`;
}

// Called on every task poll: refresh model state once a download changes, update progress.
export async function wizardTick() {
  if (!isOpen()) return;
  const next = JSON.stringify(state.tasks.filter((task) => ['download', 'repair', 'health'].includes(task.kind)).map((task) => [task.id, task.status]));
  if (next !== signature) {
    signature = next;
    await load();
  }
  renderWizard();
}

async function saveKey() {
  const provider = $('#wizardProvider').value;
  if ($('#wizardKey').value) await api('settings/key', { kind: 'translation', name: provider, value: $('#wizardKey').value });
  $('#wizardKey').value = '';
  state.boot.keys = await api('settings/keys');
  renderKeys();
  return state.boot.keys.translation_available?.[provider];
}

async function saveAndTest() {
  testError = '';
  try {
    if (!(await saveKey())) throw new Error(t('还没有填 Key'));
    testTaskId = (await startTask('diagnostic', { service: 'translation' }, false)).id;
  } catch (error) {
    testError = error.message;
  }
  renderWizard();
}

function openAsrUpgradePrompt(prompt) {
  const ready = Boolean(prompt.recommended_ready);
  const current = t(prompt.current_label || prompt.current_backend);
  dialog(
    '换用 anime-whisper 识别日语？',
    `<p>${esc(t('现在用的是 {current}。anime-whisper 听耳语和轻声更准，漏句更少。只影响之后新建的作品。', { current }))}</p>` +
      (ready ? '' : `<p class="muted">${esc(t('需要下载约 {disk} GB', { disk: prompt.disk_gb || 3.5 }))}</p>`) +
      `<button class="link" type="button" id="dismissAsrUpgrade">${t('不换，也不再提示')}</button>`,
    ready ? '换用' : '下载并换用',
    async () => {
      if (!ready) {
        if (state.tasks.some((task) => isActive(task) && task.kind !== 'diagnostic')) throw new Error(t('请等当前任务结束后再操作。'));
        await startTask('download', { model: prompt.recommended_backend }, false);
      }
      await saveParameters({ asr_backend: prompt.recommended_backend, asr_upgrade_prompt_dismissed: true }, 'def');
      state.boot.asr_upgrade_prompt = null;
      if (ready) notice(t('已换用 anime-whisper'));
      else window.dispatchEvent(new CustomEvent('navigate', { detail: { page: 'models' } }));
    },
  );
  $('#dismissAsrUpgrade').onclick = guard(async () => {
    await saveParameters({ asr_upgrade_prompt_dismissed: true }, 'def');
    state.boot.asr_upgrade_prompt = null;
    $('#dialog').classList.remove('on');
  });
}

export function initializeWizard() {
  $('#wizardNext').onclick = guard(finish);
  $('#wizardSkip').onclick = guard(finish);
  $('#wizardBody').addEventListener(
    'click',
    guard(async (event) => {
      if (event.target.closest('#wizardTest')) await saveAndTest();
      if (!event.target.closest('#wizardPick')) return;
      const { path } = await api('files/folder');
      if (!path) return;
      $('#wizardFolder').value = path;
      await saveParameters({ projects_root: path }, 'def');
    }),
  );
  $('#wizardBody').addEventListener(
    'change',
    guard(async ({ target }) => {
      if (target.id === 'wizardSource') await saveParameters({ download_source: target.value }, 'def');
      if (target.id === 'wizardFolder') await saveParameters({ projects_root: target.value }, 'def');
      if (target.id !== 'wizardProvider') return;
      testTaskId = testError = '';
      await saveParameters({ translation_provider: target.value }, 'def');
      $('#wizardKey').placeholder = state.boot.keys.translation_available?.[target.value] ? t('已填写') : '';
      $('#wizardKeyLink').innerHTML = keyLink(target.value);
      renderWizard();
    }),
  );
  $('#reopenWizard').onclick = guard(openWizard);
  if (state.boot.onboarding_required ?? !state.boot.settings.onboarding_completed) guard(openWizard)();
  else if (state.boot.asr_upgrade_prompt) openAsrUpgradePrompt(state.boot.asr_upgrade_prompt);
}
