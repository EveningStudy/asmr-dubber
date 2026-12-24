import { $, state, esc, t, icon, clock, guard, projectBusy } from './session.js';
import { isSilent, statusCell, textOf } from './project_review.js';
import { isPlaying, pause, playSentence, seek } from './player.js';

const ROW_HEIGHT = 40;
const OVERSCAN = 12;
const MAX_HISTORY = 80;
// A change to any of these makes the existing dub wrong.
const MATERIAL = ['source_text', 'zh_text', 'start_seconds', 'end_seconds', 'speaker_id'];

let undoStack = [];
let redoStack = [];
let hooks = null;
const rowHeights = new Map();
let lastWindowKey = '';
let pendingRenderAfterBlur = false;

const find = (id) => state.project?.sentences.find((s) => s.id === id);
const rowOf = (id) => $(`#rows tr[data-sentence="${CSS.escape(id)}"]`);
const editing = () => document.activeElement?.closest?.('#rows [contenteditable="true"]');

export function resetEditorHistory() {
  undoStack = [];
  redoStack = [];
  rowHeights.clear();
  lastWindowKey = '';
  pendingRenderAfterBlur = false;
}

function remember(entry) {
  undoStack.push(entry);
  if (undoStack.length > MAX_HISTORY) undoStack.shift();
  redoStack = [];
  syncUndoButtons();
}

export function recordFieldUndo(id, before, after, dub = null) {
  remember({ kind: 'fields', id, before, after, dub });
}

export function recordListUndo(before, after, beforeSelected, afterSelected) {
  remember({ kind: 'list', before: structuredClone(before), after: structuredClone(after), beforeSelected, afterSelected });
}

export function syncUndoButtons() {
  const busy = projectBusy();
  const u = $('#undoSentence'), r = $('#redoSentence');
  if (u) u.disabled = busy || undoStack.length === 0;
  if (r) r.disabled = busy || redoStack.length === 0;
}

// Undo hands the dropped dub back; the server takes it only if it still fits the line.
const DUB = ['tts_file', 'tts_cache_key', 'tts_attempt', 'tts_duration_seconds', 'tts_warning', 'tts_candidates'];
const dubOf = (sentence) => Object.fromEntries(['id', ...DUB].map((key) => [key, sentence[key]]));
const discardDub = { tts_file: null, tts_url: null, tts_candidates: [] };
function applyPatch(sentence, patch) {
  Object.assign(sentence, patch);
  if ('zh_text' in patch) sentence.target_text = patch.zh_text;
  if (MATERIAL.some((key) => key in patch)) Object.assign(sentence, discardDub);
}

async function applyHistoryEntry(entry, undoing) {
  if (!state.project || projectBusy()) return;
  if (entry.kind === 'fields') {
    const sentence = find(entry.id);
    if (!sentence) return;
    const { dub } = entry;
    entry.dub = dubOf(sentence);
    applyPatch(sentence, undoing ? entry.before : entry.after);
    state.selected = sentence.id;
    await hooks.saveRows(sentence.id, dub?.tts_file ? [dub] : []);
  } else {
    const dubbed = new Set(state.project.sentences.filter((s) => s.tts_file).map((s) => s.id));
    state.project.sentences = structuredClone(undoing ? entry.before : entry.after);
    state.selected = undoing ? entry.beforeSelected : entry.afterSelected;
    await hooks.saveRows(null, state.project.sentences.filter((s) => s.tts_file && !dubbed.has(s.id)).map(dubOf));
  }
  state.picked.clear();
  hooks.renderProject();
}

export async function undoEdit() {
  if (!undoStack.length || projectBusy()) return;
  const entry = undoStack.pop();
  redoStack.push(entry);
  await applyHistoryEntry(entry, true);
  syncUndoButtons();
}

export async function redoEdit() {
  if (!redoStack.length || projectBusy()) return;
  const entry = redoStack.pop();
  undoStack.push(entry);
  await applyHistoryEntry(entry, false);
  syncUndoButtons();
}

export async function commitSentenceEdit(sentence, before, patch, { refresh = false } = {}) {
  const previous = { ...sentence };
  recordFieldUndo(sentence.id, before, patch, dubOf(sentence));
  applyPatch(sentence, patch);
  try {
    await hooks.saveRows(sentence.id);
    if (refresh) hooks.renderProject();
    else hooks.refreshSentence(sentence.id);
  } catch (error) {
    Object.assign(sentence, previous);
    undoStack.pop();
    syncUndoButtons();
    hooks.renderProject();
    throw error;
  }
}

export const commitTimes = (sentence, start, end) =>
  commitSentenceEdit(
    sentence,
    { start_seconds: sentence.start_seconds, end_seconds: sentence.end_seconds },
    { start_seconds: start, end_seconds: end },
    { refresh: true },
  );

// The sentences an action applies to: everything picked, else the selected one.
export function selection() {
  const all = state.project?.sentences || [];
  if (state.picked.size > 1) return all.filter((s) => state.picked.has(s.id));
  return all.filter((s) => s.id === state.selected);
}

function markRows() {
  for (const row of $('#rows').querySelectorAll('tr[data-sentence]')) {
    row.classList.toggle('sel', row.dataset.sentence === state.selected);
    row.classList.toggle('picked', state.picked.has(row.dataset.sentence));
  }
}

export function selectSentence(id, { toggle = false, extend = false, move = true } = {}) {
  const { picked } = state;
  if (extend && state.selected) {
    const list = hooks.filteredSentences().map((s) => s.id);
    const [from, to] = [list.indexOf(state.selected), list.indexOf(id)].sort((a, b) => a - b);
    state.picked = new Set(list.slice(Math.max(0, from), to + 1));
  } else if (toggle) {
    if (!picked.size && state.selected) picked.add(state.selected);
    if (!picked.delete(id)) picked.add(id);
    state.selected = picked.has(id) ? id : [...picked].at(-1) || id;
  } else {
    picked.clear();
    state.selected = id;
  }
  markRows();
  const sentence = find(state.selected);
  if (move && sentence && !toggle && !extend && !isPlaying()) seek(sentence.start_seconds);
  window.dispatchEvent(new Event('sentence-selected'));
}

export function refreshRowUI(id) {
  const sentence = find(id);
  const cell = sentence && rowOf(id)?.querySelector('.state');
  if (cell) cell.innerHTML = statusCell(sentence);
}

export function refreshStates() {
  for (const row of $('#rows').querySelectorAll('tr[data-sentence]')) refreshRowUI(row.dataset.sentence);
}

function computeOffsets(sentences) {
  const offsets = new Float64Array(sentences.length + 1);
  sentences.forEach((s, i) => (offsets[i + 1] = offsets[i] + (rowHeights.get(s.id) || ROW_HEIGHT)));
  return offsets;
}

export function speakersOf(project) {
  const found = new Set(['S01', 'S02', ...Object.keys(project?.speaker_references || {})]);
  for (const s of project?.sentences || []) if (s.speaker_id?.trim()) found.add(s.speaker_id.trim());
  return [...found].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
}

export function speakerOptions(speakers, current) {
  const known = speakers.map((name) => `<option value="${esc(name)}"${name === current ? ' selected' : ''}>${esc(name)}</option>`);
  return `<option value=""${current ? '' : ' selected'}>—</option>${known.join('')}<option value="__new__">${esc(t('新增…'))}</option>`;
}

function rowHTML(sentence, { speakers, busy, anchor, language }) {
  const id = esc(sentence.id);
  const silent = isSilent(sentence);
  const classes = [
    !sentence.enabled && !silent && 'off',
    sentence.id === state.selected && 'sel',
    state.picked.has(sentence.id) && 'picked',
    sentence.id === state.playing && 'now',
  ].filter(Boolean);
  const label = t('播放这一句');
  return (
    `<tr data-sentence="${id}" class="${classes.join(' ')}"><td class="mark"><button type="button" class="btn quiet icon" data-play-source="${id}" title="${label}" aria-label="${label}">${icon('play')}</button>${
      sentence.id === anchor ? `<span class="anchor" title="${t('参考句')}">${icon('mark')}</span>` : ''
    }</td><td class="time">${clock(sentence.start_seconds)}</td>` +
    `<td class="spk"><select class="spk-select" data-row-field="speaker_id" aria-label="${t('说话人')}"${busy ? ' disabled' : ''}>${speakerOptions(speakers, (sentence.speaker_id || '').trim())}</select></td>` +
    `<td lang="${esc(language)}" contenteditable="${!busy}" spellcheck="false" data-row-field="source_text">${esc(sentence.source_text)}</td>` +
    `<td contenteditable="${!busy}" spellcheck="false" data-row-field="zh_text"${silent ? ` data-empty="${t('无台词')}"` : ''}>${esc(textOf(sentence))}</td>` +
    `<td class="state">${statusCell(sentence)}</td></tr>`
  );
}

export function renderVirtualRows(sentences, selectedId, { force = false } = {}) {
  if (!state.project) return;
  if (!force && editing()) {
    pendingRenderAfterBlur = true;
    return;
  }
  const box = $('.tablebox');
  const busy = projectBusy();
  const total = sentences.length;
  const scrollTop = box ? box.scrollTop : 0;
  const viewHeight = box && box.clientHeight > 0 ? box.clientHeight : 560;
  const offsets = computeOffsets(sentences);
  const first = offsets.findIndex((_, i) => i === total || offsets[i + 1] > scrollTop);
  let last = first;
  while (last < total && offsets[last] < scrollTop + viewHeight) last += 1;
  const startIdx = Math.max(0, first - OVERSCAN);
  const endIdx = Math.min(total, Math.max(startIdx + 40, last + OVERSCAN));
  const speakers = speakersOf(state.project);
  const windowKey = `${startIdx}:${endIdx}:${total}:${selectedId}:${busy}:${speakers.join(',')}`;
  if (!force && windowKey === lastWindowKey) return;
  lastWindowKey = windowKey;
  const { settings = {}, source_language: language = 'ja', reference_external: external } = state.project;
  const anchor = external ? '' : settings.tts_reference_sentence_id;
  const html = sentences
    .slice(startIdx, endIdx)
    .map((sentence) => rowHTML(sentence, { speakers, busy, anchor, language }))
    .join('');
  // A hidden speaker column must not come back as an empty one.
  const columns = $('#sentences')?.classList?.contains('multi') ? 6 : 5;
  const spacer = (height) => (height > 0 ? `<tr class="vs-spacer" aria-hidden="true"><td colspan="${columns}" style="height:${height}px"></td></tr>` : '');
  const body = $('#rows');
  body.innerHTML = spacer(offsets[startIdx]) + html + spacer(offsets[total] - offsets[endIdx]);
  for (const row of body.querySelectorAll?.('tr[data-sentence]') || [])
    if (row.offsetHeight > 0) rowHeights.set(row.dataset.sentence, row.offsetHeight);
}

export function scrollToSentenceIndex(index) {
  const box = $('.tablebox');
  if (!box || index < 0) return;
  const list = hooks?.filteredSentences?.() || [];
  const top = list.length > index ? computeOffsets(list)[index] : index * ROW_HEIGHT;
  const height = box.clientHeight || 480;
  if (top < box.scrollTop + ROW_HEIGHT || top > box.scrollTop + height - ROW_HEIGHT * 2)
    box.scrollTop = Math.max(0, top - Math.floor(height * 0.35));
}

// Scroll a sentence into the window, draw its row and optionally put the cursor in a cell.
export function revealSentence(id, field = '') {
  const list = hooks.filteredSentences();
  scrollToSentenceIndex(list.findIndex((s) => s.id === id));
  renderVirtualRows(list, id, { force: true });
  hooks.syncBusy();
  const cell = field && rowOf(id)?.querySelector(`[data-row-field="${field}"]`);
  if (!cell) return;
  cell.focus({ preventScroll: true });
  const range = window.getSelection();
  range?.selectAllChildren(cell);
  range?.collapseToEnd();
}

const isVisible = (id) => {
  const row = rowOf(id)?.getBoundingClientRect();
  const box = $('.tablebox').getBoundingClientRect();
  return Boolean(row && row.bottom > box.top && row.top < box.bottom);
};

// While playing on, the table follows as long as the current line was in view.
function followPlayback({ detail: { id, before } }) {
  const follow = id && before && !editing() && isVisible(before) && !isVisible(id);
  rowOf(before)?.classList.remove('now');
  if (follow) revealSentence(id);
  rowOf(id)?.classList.add('now');
}

function onEditKey(event, cell) {
  if (event.key === 'Escape' || (event.key === 'Enter' && !event.shiftKey && !event.isComposing)) {
    event.preventDefault();
    const { rowField } = cell.dataset;
    const { sentence } = cell.closest('tr').dataset;
    cell.blur();
    if (event.key === 'Escape' || event.ctrlKey || event.metaKey) return;
    // Enter goes on to the line below, for reading through a translation.
    const list = hooks.filteredSentences();
    const next = list[list.findIndex((s) => s.id === sentence) + 1];
    if (!next) return;
    selectSentence(next.id);
    revealSentence(next.id, rowField);
  }
}

async function onTableKey(event) {
  const list = hooks.filteredSentences();
  const mod = event.ctrlKey || event.metaKey;
  const key = event.key.toLowerCase();
  if (mod && key === 'z') return event.shiftKey ? redoEdit() : undoEdit();
  if (mod && key === 'y') return redoEdit();
  if (!list.length) return false;
  const index = Math.max(0, list.findIndex((s) => s.id === state.selected));
  if (mod && key === 'a') {
    state.picked = new Set(list.map((s) => s.id));
    markRows();
    window.dispatchEvent(new Event('sentence-selected'));
  } else if (key === 'arrowdown' || key === 'arrowup') {
    const next = list[Math.max(0, Math.min(list.length - 1, index + (key === 'arrowdown' ? 1 : -1)))];
    selectSentence(next.id);
    revealSentence(next.id);
  } else if (key === ' ') {
    if (isPlaying()) pause();
    else await playSentence(list[index]);
  } else if (key === 'enter' && !projectBusy()) revealSentence(list[index].id, 'zh_text');
  else if (key === 'delete' && !projectBusy()) await hooks.deleteSelection();
  else if (key === 'escape' && state.picked.size) selectSentence(state.selected, { move: false });
  else return false;
  return true;
}

export function initializeSentenceEditor(editorHooks) {
  hooks = editorHooks;
  let framePending = false;
  $('.tablebox')?.addEventListener(
    'scroll',
    () => {
      if (framePending || !state.project) return;
      framePending = true;
      requestAnimationFrame(() => {
        framePending = false;
        renderVirtualRows(hooks.filteredSentences(), state.selected);
        hooks.syncBusy();
      });
    },
    { passive: true },
  );
  document.addEventListener('focusout', () => {
    if (!pendingRenderAfterBlur || !state.project) return;
    setTimeout(() => {
      if (!pendingRenderAfterBlur || !state.project || editing()) return;
      pendingRenderAfterBlur = false;
      renderVirtualRows(hooks.filteredSentences(), state.selected, { force: true });
      hooks.syncBusy();
    }, 0);
  });
  // Only the text of what is pasted; styles from a web page would end up in the table.
  document.addEventListener('paste', (event) => {
    if (!event.target.closest?.('#rows [contenteditable="true"]')) return;
    event.preventDefault();
    document.execCommand('insertText', false, event.clipboardData.getData('text/plain').replace(/\s*\n\s*/g, ' '));
  });
  window.addEventListener('sentence-playing', followPlayback);
  document.addEventListener(
    'keydown',
    guard(async (event) => {
      if (state.page !== 'project' || !state.project || $('.mask.on')) return;
      const cell = event.target.closest('[contenteditable="true"]');
      if (cell) {
        onEditKey(event, cell);
        return;
      }
      if (event.target.closest('input, textarea, select, .menu')) return;
      if ([' ', 'Enter'].includes(event.key) && event.target.closest('button, summary, a')) return;
      const handled = [' ', 'ArrowUp', 'ArrowDown', 'Enter', 'Delete', 'Escape'].includes(event.key) || ((event.ctrlKey || event.metaKey) && /^[azy]$/i.test(event.key));
      if (!handled) return;
      event.preventDefault();
      await onTableKey(event);
    }),
  );
}
