import {
  $, $$, state, api, esc, t, options, field, clock, dialog, upload, startTask, guard, notice, fileName, chosen, segment,
} from './session.js';
import { openProject } from './projects.js';
import { openProjectDialog, transcriptDialog } from './project_dialogs.js';
import { workDialog } from './batch.js';
import { productChanges } from './presets.js';
import { saveParameters } from './forms.js';
import { modelState, modelWarning } from './models.js';
import { inAppWindow, postFilesToWindow } from './desktop.js';

const LANGUAGES = [['日语', 'ja'], ['英语', 'en'], ['中文', 'zh']];
const PRODUCTS = { replacement: 'replacement', both: 'replacement', subtitles: 'subtitles', source_subtitles: 'subtitles' };
// Kept for a reload that happens while the file is still being prepared.
const PENDING = 'new-work';
const remember = (wanted) => sessionStorage.setItem(PENDING, JSON.stringify(wanted));
const remembered = () => JSON.parse(sessionStorage.getItem(PENDING) || 'null');

const parameter = (key) => state.boot.parameters.find((item) => item.key === key);

function backendOptions(key, language) {
  const { options: choices, options_when: rules = {} } = parameter(key);
  return choices.filter(([, id]) => !rules[id]?.source_language || rules[id].source_language.includes(language));
}

// What would stop this run half way, said before it starts.
function missingParts() {
  const lines = [];
  const recognition = $('#newRecognition').value;
  const { translation_provider: provider } = state.boot.settings;
  const translates = chosen('newStop') !== 'analyze' && $('#newLanguage').value !== $('#newTarget').value;
  if (translates && provider === 'local_llm' && modelState(state.boot.settings.translation_model) === 'missing')
    lines.push(['翻译模型还没有下载', 'models']);
  else if (translates && !state.boot.keys.translation_available?.[provider]) lines.push(['翻译服务还没有填 Key', 'keys']);
  // A full dub separates the voice before anything else.
  if (chosen('newProduct') === 'replacement' && modelState('separation_roformer') === 'missing')
    lines.push(['人声分离模型还没有下载', 'models']);
  if (chosen('newProduct') !== 'subtitles' && modelState($('#newVoice').value) === 'missing')
    lines.push(['配音模型还没有下载', 'models']);
  else if (chosen('newProduct') !== 'subtitles' && state.boot.settings.tts_asr_quality_check && !['dub_check', 'faster_whisper'].some((id) => modelState(id) === 'ready') && modelState('dub_check'))
    lines.push(['配音检查模型还没有下载，读错的句子不会自动重配', 'models']);
  return modelWarning(recognition) + lines
    .map(([text, tab]) => `<p class="stat warn">${t(text)} <button type="button" class="link" data-go="settings" data-set="${tab}">${t('去设置')}</button></p>`)
    .join('');
}

function syncDialog() {
  const imported = chosen('newLines') === 'import';
  $('#newStopField').hidden = imported;
  $('#newVoice').closest('.field').hidden = chosen('newProduct') === 'subtitles';
  $('#newMissing').innerHTML = imported ? '' : missingParts();
}

export function openCreateDialog(source) {
  const defaults = state.boot.settings;
  const language = defaults.default_source_language;
  const select = (id, choices, value) => `<span class="control"><select id="${id}">${options(choices, value)}</select></span>`;
  dialog(
    '新建',
    `<div class="source-line"><span class="clip" title="${esc(source.path)}">${esc(source.name)}</span>${source.duration ? `<span class="num">${clock(source.duration)}</span>` : ''}</div>` +
      field('成品', segment('newProduct', [['双语版', 'dubbing'], ['完全配音', 'replacement'], ['仅字幕', 'subtitles']], PRODUCTS[defaults.autoflow_default_content] || 'dubbing')) +
      field('语言', `<span class="lang-pair"><select id="newLanguage" aria-label="${t('原文')}">${options(LANGUAGES, language)}</select><span class="faint">${t('到')}</span><select id="newTarget" aria-label="${t('译文')}">${options([['中文', 'zh'], ['英语', 'en']], defaults.tts_target_language)}</select></span>`) +
      field('台词', segment('newLines', [['自动识别', 'auto'], ['导入字幕或台本', 'import']], 'auto')) +
      `<div id="newStopField">${field('停在', segment('newStop', [['识别后', 'analyze'], ['翻译后', 'translate'], ['不停', 'export']], defaults.default_stop_after))}</div>` +
      `<details class="more"><summary>${t('更多选项')}</summary>${field('识别模型', select('newRecognition', backendOptions('asr_backend', language), defaults.asr_backend))}${field('配音模型', select('newVoice', parameter('tts_backend').options, defaults.tts_backend))}${field('区分说话人', `<input type="checkbox" id="newSpeakers"${defaults.asr_diarize_speakers ? ' checked' : ''}>`)}</details>` +
      '<div id="newMissing"></div>',
    '开始',
    async () => {
      const wanted = {
        content: chosen('newProduct'),
        imports: chosen('newLines') === 'import',
        until: chosen('newStop'),
        changes: {},
      };
      // Only what differs from the defaults: choosing a model also resets its version.
      if ($('#newRecognition').value !== defaults.asr_backend) wanted.changes.asr_backend = $('#newRecognition').value;
      if ($('#newVoice').value !== defaults.tts_backend) wanted.changes.tts_backend = $('#newVoice').value;
      if ($('#newSpeakers').checked !== defaults.asr_diarize_speakers) wanted.changes.asr_diarize_speakers = $('#newSpeakers').checked;
      const task = await startTask(
        'create',
        { source: source.path, source_language: $('#newLanguage').value, target_language: $('#newTarget').value },
        false,
      );
      remember({ ...wanted, task: task.id });
    },
  );
  let picked = '';
  $('#newRecognition').onchange = () => (picked = $('#newRecognition').value);
  $('#newLanguage').onchange = () => {
    const choices = backendOptions('asr_backend', $('#newLanguage').value);
    const fits = (id) => choices.some(([, choice]) => choice === id);
    // The person's own pick, then the default, then a model that is already here.
    const ready = choices.find(([, id]) => modelState(id) === 'ready')?.[1];
    $('#newRecognition').innerHTML = options(choices, [picked, defaults.asr_backend, ready].find(fits) || 'faster_whisper');
    syncDialog();
  };
  $('#dialogBody').onchange = syncDialog;
  $$('#dialogBody .seg').forEach((node) => node.addEventListener('segment', syncDialog));
  syncDialog();
}

// The new project exists: give it the chosen product, then run it as far as asked.
export async function finishCreation(task) {
  const wanted = remembered();
  // Another tab that only watches the tasks stays where it is.
  if (wanted?.task !== task.id) return;
  sessionStorage.removeItem(PENDING);
  await openProject(task.result.manifest);
  const { changes } = await productChanges(wanted.content);
  await saveParameters({ ...changes, ...wanted.changes }, 'proj');
  if (wanted.imports) await transcriptDialog();
  else await startTask('auto', { until: wanted.until });
}

async function openFile(file) {
  notice(t('正在复制文件…'));
  const uploaded = await upload(file);
  $('#notice').hidden = true;
  openCreateDialog({ path: uploaded.path, name: file.name });
}

async function openPaths({ files = [], folders = [] }) {
  if (folders.length) await workDialog('', folders[0]);
  else if (files.length > 1) notice(t('多个文件请放进一个文件夹再打开'), true);
  else if (files.length) openCreateDialog({ path: files[0], name: fileName(files[0]) });
}

function initializeDropping() {
  const page = $('#home');
  const list = $('#works');
  let depth = 0;
  const external = (event) => event.dataTransfer?.types.includes('Files');
  const leave = () => {
    depth = 0;
    list.classList.remove('dropping');
  };
  page.addEventListener('dragenter', (event) => {
    if (!external(event)) return;
    depth += 1;
    list.classList.add('dropping');
  });
  page.addEventListener('dragleave', (event) => {
    if (external(event) && --depth <= 0) leave();
  });
  // A file dropped anywhere else must not replace the page.
  window.addEventListener('dragover', (event) => external(event) && event.preventDefault());
  window.addEventListener(
    'drop',
    guard(async (event) => {
      if (!external(event)) return;
      event.preventDefault();
      leave();
      if (state.page !== 'home' || $('.mask.on')) return;
      const files = [...event.dataTransfer.files];
      if (inAppWindow()) {
        // The window knows the real paths, so nothing is copied and folders work too.
        await openPaths(await postFilesToWindow(files));
        return;
      }
      if (event.dataTransfer.items[0]?.webkitGetAsEntry?.()?.isDirectory) throw new Error(t('浏览器里请用“打开文件夹”按钮'));
      if (files.length > 1) throw new Error(t('多个文件请放进一个文件夹再打开'));
      if (files[0]) await openFile(files[0]);
    }),
  );
}

export function initializeNewWork() {
  window.addEventListener('models-refreshed', () => { if ($('#newRecognition')) syncDialog(); });
  $('#pickLocalMedia').onclick = guard(async () => {
    const picked = await api('files/media');
    if (!picked.native) $('#mediaFile').click();
    else if (picked.path) openCreateDialog(picked);
  });
  $('#mediaFile').onchange = guard(async (event) => {
    const [file] = event.target.files;
    event.target.value = '';
    if (file) await openFile(file);
  });
  $('#openExisting').onclick = guard(() => openProjectDialog(openProject));
  $('#openProjectsFolder').onclick = guard(() => api('storage/open', { key: 'projects' }));
  initializeDropping();
}
