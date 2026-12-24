import {
  $, state, api, esc, t, isActive, options, field, dialog, guard, chooseFile, upload, fileName,
} from './session.js';
import { referenceDialog } from './project_dialogs.js';
import { openProject } from './projects.js';
import { renderHistory } from './batch_view.js';
import { refreshHome, renderWorks, waitingPlans } from './works.js';
import { startBatchChecked, exportDiagnostics } from './batch_preflight.js';
import { requestNotifyPermission } from './notify.js';

export { exportDiagnostics };

let scan = null,
  editing = '',
  selected = new Set(),
  refCountdownTimer = null,
  lastRefKey = '';

const activeBatch = () => state.tasks.find((task) => task.kind === 'batch' && isActive(task));
const LANGUAGES = [['日语', 'ja'], ['英语', 'en'], ['中文', 'zh']];

export async function refreshReference() {
  const value = await api('batch/reference');
  $('#setQueueReference').textContent = t(value.audio ? '更换共用参考音频' : '所有排队作品共用参考音频');
  $('#clearQueueReference').hidden = !value.audio;
}

async function queueReferenceDialog() {
  const value = await api('batch/reference');
  let external = value.audio ? { path: value.audio, url: value.url } : null;
  dialog(
    '共用参考音频',
    `<div class="field"><span class="fl">${t('文件')}</span><span class="control"><span id="queueReferenceFile" class="grow clip"></span><button class="btn" id="pickQueueReference">${t('选择文件')}</button></span></div>` +
      `<audio id="queueReferenceAudio" controls hidden></audio>${field('参考文字', `<textarea id="queueReferenceText">${esc(value.text || '')}</textarea>`)}` +
      field('语言', `<span class="control"><select id="queueReferenceLanguage">${options([['跟随作品', 'auto'], ...LANGUAGES], value.language || 'auto')}</select></span>`),
    '使用',
    async () => {
      if (!external) throw new Error(t('请选择音频文件'));
      await api('batch/reference', {
        external: external.path, text: $('#queueReferenceText').value, language: $('#queueReferenceLanguage').value,
      });
      await refreshReference();
    },
  );
  const preview = () => {
    $('#queueReferenceFile').textContent = external ? fileName(external.path) : '';
    $('#queueReferenceAudio').hidden = !external?.url;
    if (external?.url) $('#queueReferenceAudio').src = external.url;
  };
  $('#pickQueueReference').onclick = guard(async () => {
    const file = await chooseFile('audio/*');
    if (file) {
      external = await upload(file);
      preview();
    }
  });
  preview();
}

const secondsLeft = (deadline) => Math.max(0, Math.ceil(deadline - Date.now() / 1000));

function updateRefCountdown(deadline) {
  const node = $('#batchRefCountdown');
  if (node && deadline) node.textContent = t('{seconds} 秒后自动选择', { seconds: secondsLeft(deadline) });
}

function stopCountdown() {
  clearInterval(refCountdownTimer);
  refCountdownTimer = null;
}

// A work that waits for its voice reference asks here, and goes on by itself when time is up.
function renderReferenceRequest(request) {
  if (!request) {
    stopCountdown();
    lastRefKey = '';
    $('#batchReference').innerHTML = '';
    return;
  }
  const key = `${request.request_id || ''}:${request.project_json || ''}:${request.deadline_epoch || ''}`;
  if (key !== lastRefKey) {
    lastRefKey = key;
    $('#batchReference').innerHTML = `<div class="banner"><span class="grow clip">${esc(t('选择“{name}”的参考音频', { name: request.work || '' }))}</span><span class="muted" id="batchRefCountdown"></span><button class="btn" id="chooseBatchReference">${t('选择')}</button></div>`;
    $('#chooseBatchReference').onclick = guard(() => referenceDialog(request.project_json, true));
  }
  updateRefCountdown(request.deadline_epoch);
  if (request.deadline_epoch && !refCountdownTimer)
    refCountdownTimer = setInterval(() => {
      const deadline = activeBatch()?.reference?.deadline_epoch;
      if (deadline) updateRefCountdown(deadline);
      else stopCountdown();
    }, 1000);
}

export function renderBatch() {
  const active = activeBatch();
  $('#setQueueReference').disabled = !!active || !state.queue.length;
  renderReferenceRequest(active?.reference);
  const history = state.tasks.filter((task) => task.kind === 'batch' && !task.hidden && !isActive(task));
  $('#historyBox').hidden = !history.length;
  if ($('#historyBox').open) $('#batchHistory').innerHTML = renderHistory(history);
  renderWorks();
}

function syncTaskFieldVisibility() {
  const subtitlesOnly = $('#batchContent').value === 'subtitles';
  const mode = $('#batchMode');
  mode.disabled = subtitlesOnly;
  if (subtitlesOnly) mode.value = 'audio';
  const audio = mode.value === 'audio';
  for (const id of ['batchBackground', 'batchEmbed']) $(`#${id}`).closest('.field').hidden = audio;
  $('#batchCoverImage').hidden = audio || !$('#batchCoverImage').getAttribute('src');
}

const select = (id, choices, value) => `<span class="control"><select id="${id}">${options(choices, value)}</select></span>`;
const check = (id, on) => `<input type="checkbox" id="${id}"${on ? ' checked' : ''}>`;

function moreFields() {
  const defaults = state.boot.settings;
  return [
    field('字幕', select('batchSubtitle', [['双语', 'bilingual'], ['仅译文', 'zh'], ['仅原文', 'source']], defaults.autoflow_subtitle_language)),
    field('格式', select('batchMode', [['音频', 'audio'], ['视频', 'video_normal'], ['和谐视频', 'video_harmonized']], defaults.autoflow_default_mode)),
    field('视频画面', select('batchBackground', [['黑色背景', 'black']], 'black')),
    `<img class="cover" id="batchCoverImage" hidden alt="${t('视频画面')}">`,
    field('烧录字幕', check('batchEmbed', defaults.autoflow_embed_subtitles)),
    field('多条音轨', select('batchLayout', [['合并成一个', 'merged'], ['每轨单独', 'separate'], ['都要', 'both']], defaults.autoflow_default_layout)),
    field('包含特典', check('workBonus', defaults.autoflow_include_bonus)),
    field('重新处理', check('batchRebuild', false)),
  ].join('');
}

async function scanFolder(folder, includeBonus) {
  scan = await api('batch/scan', { folder, include_bonus: includeBonus });
  selected = new Set(scan.track_items.map((track) => track.id));
}

const samePath = (a, b) => a.replaceAll('/', '\\').toLowerCase() === b.replaceAll('/', '\\').toLowerCase();

export async function workDialog(identifier = '', folder = '') {
  // A folder that is already listed is changed, not added twice.
  if (folder) identifier ||= state.queue.find((plan) => samePath(plan.folder, folder))?.plan_id || '';
  editing = identifier;
  scan = null;
  selected.clear();
  dialog(
    identifier ? '修改' : '添加文件夹',
    `<div class="field"><label class="fl" for="workFolder">${t('文件夹')}</label><span class="control"><input type="text" id="workFolder"><button class="btn" id="chooseWorkFolder">${t('更改')}</button></span></div>` +
      field('音频版本', select('workEdition', [], '')) +
      field('成品', select('batchContent', [['双语版', 'dubbing'], ['完全配音', 'replacement'], ['两种都要', 'both'], ['原声加字幕', 'source_subtitles'], ['仅字幕', 'subtitles']], state.boot.settings.autoflow_default_content)) +
      `<details class="more" id="trackBox"><summary id="trackSummary"></summary><button type="button" class="link" id="toggleAllTracks"></button><div class="tracks" id="workTracks"></div></details>` +
      `<details class="more"><summary>${t('更多选项')}</summary>${moreFields()}</details>`,
    identifier ? '保存修改' : '加入队列',
    async () => {
      if (!scan) throw new Error(t('请先选择文件夹'));
      if (!selected.size) throw new Error(t('至少选一条音轨'));
      await api('batch/save', {
        folder: scan.folder,
        edition: $('#workEdition').value,
        sources: scan.source_payloads.filter((_, index) => selected.has(scan.track_items[index].id)),
        mode: $('#batchMode').value,
        layout: $('#batchLayout').value,
        background: $('#batchBackground').value,
        embed_subtitles: $('#batchEmbed').checked,
        rebuild: $('#batchRebuild').checked,
        content: $('#batchContent').value,
        subtitle_language: $('#batchSubtitle').value,
        editing,
      });
      await refreshHome();
    },
  );
  $('#trackBox').hidden = true;
  bindWorkDialog();
  syncTaskFieldVisibility();
  if (identifier) await fillFromPlan(identifier);
  else if (folder) {
    await scanFolder(folder, $('#workBonus').checked);
    renderScan();
  }
}

function bindWorkDialog() {
  $('#workFolder').onchange = guard(async () => {
    await scanFolder($('#workFolder').value, $('#workBonus').checked);
    renderScan();
  });
  $('#chooseWorkFolder').onclick = guard(async () => {
    const result = await api('files/folder');
    if (!result.path) return;
    await scanFolder(result.path, $('#workBonus').checked);
    renderScan();
  });
  $('#workEdition').onchange = $('#workBonus').onchange = guard(async () => {
    if (!scan) return;
    const view = await api('batch/edition', {
      folder: scan.folder, edition: $('#workEdition').value, include_bonus: $('#workBonus').checked,
    });
    Object.assign(scan, view);
    selected = new Set(scan.track_items.map((track) => track.id));
    renderTracks();
  });
  const background = $('#batchBackground');
  let generation = 0;
  background.onchange = guard(async () => {
    if (!scan) return;
    const current = ++generation;
    const result = await api('batch/background', { folder: scan.folder, background: background.value });
    if (current === generation && background.isConnected) renderCover(result.preview);
  });
  $('#batchContent').onchange = $('#batchMode').onchange = syncTaskFieldVisibility;
  $('#toggleAllTracks').onclick = () => {
    if (selected.size === scan.track_items.length) selected.clear();
    else selected = new Set(scan.track_items.map((track) => track.id));
    renderTracks();
  };
}

async function fillFromPlan(identifier) {
  scan = await api('batch/edit', { identifier });
  selected = new Set(scan.track_items.map((track) => track.id));
  const plan = state.queue.find((item) => item.plan_id === identifier);
  $('#workBonus').checked = scan.include_bonus;
  $('#batchMode').value = scan.mode;
  $('#batchLayout').value = scan.layout;
  $('#batchEmbed').checked = scan.embed_subtitles;
  $('#batchRebuild').checked = scan.rebuild;
  $('#batchSubtitle').value = scan.subtitle_language;
  $('#batchContent').value =
    plan?.edition.output_policy?.content ||
    (scan.source_subtitles_only ? 'subtitles' : scan.subtitles_only ? 'source_subtitles' : 'dubbing');
  renderScan();
  syncTaskFieldVisibility();
}

function renderScan() {
  $('#workFolder').value = scan.folder;
  $('#workEdition').innerHTML = options(scan.edition_choices, scan.selected_edition);
  $('#workEdition').closest('.field').hidden = scan.edition_choices.length < 2;
  $('#batchBackground').innerHTML = options(scan.background_choices, scan.selected_background);
  renderCover(scan.preview);
  renderTracks();
}

function renderCover(url) {
  const image = $('#batchCoverImage');
  if (url) image.src = url;
  else image.removeAttribute('src');
  image.hidden = !url || $('#batchMode').value === 'audio';
}

const chosen = (choices) => choices.find((item) => item.selected)?.value || '';
const pairs = (choices) => choices.map((item) => [item.label, item.value]);

function trackHTML(track, index, count) {
  const on = selected.has(track.id);
  const id = esc(track.id);
  const move = (direction, disabled, glyph) =>
    `<button class="btn quiet icon small" data-track-${direction}="${index}"${disabled ? ' disabled' : ''} aria-label="${t(direction === 'up' ? '上移' : '下移')}">${glyph}</button>`;
  // Language and timing only matter for a track that brings its own subtitles.
  const extra = track.transcript_choices.length > 1
    ? `<div class="extra"><select data-track-subtitle="${id}">${options(pairs(track.transcript_choices), chosen(track.transcript_choices))}</select><select data-track-language="${id}"${chosen(track.transcript_choices) ? '' : ' hidden'}>${options(pairs(track.language_choices), chosen(track.language_choices))}</select><select data-track-mode="${id}"${chosen(track.transcript_choices) ? '' : ' hidden'}>${options(pairs(track.timing_choices.filter((item) => !item.disabled)), chosen(track.timing_choices))}</select></div>`
    : '';
  return `<div class="track${on ? '' : ' dim'}" data-track="${id}"><input type="checkbox" data-track-enabled="${id}"${on ? ' checked' : ''} aria-label="${esc(track.path)}"><span class="clip" title="${esc(track.path)}">${esc(track.path)}</span>${move('up', index === 0, '↑')}${move('down', index === count - 1, '↓')}${extra}</div>`;
}

function renderTracks() {
  const { track_items: items } = scan;
  $('#trackBox').hidden = false;
  $('#trackSummary').textContent = t('音轨 {selected} / {total}', { total: items.length, selected: selected.size });
  $('#toggleAllTracks').hidden = !items.length;
  $('#toggleAllTracks').textContent = t(selected.size === items.length ? '全不选' : '全选');
  $('#workTracks').innerHTML = items.map((track, index) => trackHTML(track, index, items.length)).join('');
}

async function moveTrack(button) {
  const up = button.hasAttribute('data-track-up');
  const index = Number(up ? button.dataset.trackUp : button.dataset.trackDown);
  const target = up ? index - 1 : index + 1;
  const order = scan.track_items.map((track) => track.id);
  if (target < 0 || target >= order.length) return;
  [order[target], order[index]] = [order[index], order[target]];
  Object.assign(scan, await api('batch/tracks', { folder: scan.folder, sources: scan.source_payloads, order }));
  renderTracks();
}

async function setTrackSubtitle(node, track) {
  const row = node.closest('[data-track]');
  const value = (name) => $(`[data-track-${name}]`, row).value;
  const result = await api('batch/subtitle', {
    folder: scan.folder, sources: scan.source_payloads, track, file: value('subtitle'), language: value('language'), mode: value('mode'),
  });
  Object.assign(scan, result);
  renderTracks();
}

function initializeDragging() {
  let dragged = '';
  const queue = $('#batchQueue');
  const clear = () => queue.querySelectorAll('.over').forEach((row) => row.classList.remove('over'));
  queue.ondragstart = (event) => {
    dragged = event.target.closest('[data-plan-row]')?.dataset.planRow || '';
    event.dataTransfer.setData('application/x-asmr-row', dragged);
  };
  queue.ondragover = (event) => {
    if (!dragged) return;
    event.preventDefault();
    clear();
    event.target.closest('[data-plan-row]')?.classList.add('over');
  };
  queue.ondragend = () => {
    dragged = '';
    clear();
  };
  queue.ondrop = guard(async (event) => {
    if (!dragged) return;
    event.preventDefault();
    const target = event.target.closest('[data-plan-row]')?.dataset.planRow;
    const moved = dragged;
    dragged = '';
    clear();
    if (!target || target === moved) return;
    const order = state.queue.map((plan) => plan.plan_id).filter((id) => id !== moved);
    order.splice(order.indexOf(target), 0, moved);
    state.queue = await api('batch/reorder', { order });
    renderWorks();
  });
}

export function initializeBatch() {
  $('#setQueueReference').onclick = guard(queueReferenceDialog);
  $('#clearQueueReference').onclick = guard(async () => {
    await api('batch/reference', { clear: true });
    await refreshReference();
  });
  guard(refreshReference)();
  window.addEventListener('batch-reference-changed', guard(refreshReference));
  window.addEventListener('settings-changed', guard(refreshReference));
  $('#historyBox').ontoggle = renderBatch;
  $('#addWork').onclick = guard(async () => {
    const { path } = await api('files/folder');
    // Without a system dialog the path is typed into the form.
    if (path || !state.boot.windows) await workDialog('', path);
  });
  $('#runBatch').onclick = guard(async () => {
    requestNotifyPermission();
    $('#runBatch').disabled = true;
    try {
      await startBatchChecked(waitingPlans);
    } finally {
      $('#runBatch').disabled = false;
      renderBatch();
    }
  });
  initializeDragging();
  document.addEventListener(
    'click',
    guard(async (event) => {
      const hide = event.target.closest('[data-dismiss-batch]');
      if (hide) {
        await api('tasks/dismiss', { identifier: hide.dataset.dismissBatch });
        state.tasks = await api('tasks/list');
        renderBatch();
        return;
      }
      const project = event.target.closest('[data-open-batch-project]');
      if (project) {
        await openProject(project.dataset.openBatchProject);
        return;
      }
      const track = event.target.closest('[data-track-up],[data-track-down]');
      if (track) {
        await moveTrack(track);
        return;
      }
      const output = event.target.closest('[data-batch-output]');
      if (output) await api('batch/open', { path: output.dataset.batchOutput });
    }),
  );
  document.addEventListener(
    'change',
    guard(async (event) => {
      const { trackEnabled, trackSubtitle, trackLanguage, trackMode } = event.target.dataset;
      if (trackEnabled) {
        if (event.target.checked) selected.add(trackEnabled);
        else selected.delete(trackEnabled);
        renderTracks();
        return;
      }
      const track = trackSubtitle || trackLanguage || trackMode;
      if (track) await setTrackSubtitle(event.target, track);
    }),
  );
}

