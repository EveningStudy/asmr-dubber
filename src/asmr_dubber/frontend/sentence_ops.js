import { $, state, api, t, guard, flushSaves, projectBusy, startTask } from './session.js';
import { textOf } from './project_review.js';
import { position } from './player.js';
import { recordListUndo, revealSentence, selection } from './sentence_editor.js';

const SHORTEST = 0.2;
const BREAKS = /[，。！？、；：…,.!?;:\s]/;
let hooks = null, caret = null, serial = 0;

const find = (id) => state.project.sentences.find((s) => s.id === id);
const newId = () => `s${Date.now()}${(serial = (serial + 1) % 10)}`;
const blank = {
  enabled: true, original_audio_enabled: null, original_audio_gain_db: 0, chinese_audio_enabled: true, chinese_audio_gain_db: 0, tts_candidates: [],
};

function ready() {
  if (projectBusy()) throw new Error(t('请等当前任务结束后再操作。'));
  const items = selection();
  if (!items.length) throw new Error(t('先选一句'));
  return items;
}

// Every change of the list itself is one step for undo and one save.
async function replaceList(next, selected) {
  await flushSaves();
  recordListUndo(state.project.sentences, next, state.selected, selected);
  state.project.sentences = next;
  state.selected = selected;
  state.picked.clear();
  await hooks.saveRows();
  hooks.renderProject();
}

const spaced = (language) => language === 'en';
const join = (texts, language) => texts.filter(Boolean).join(spaced(language) ? ' ' : '');

export function mergeSentences(items, project) {
  const first = items[0];
  const text = join(items.map(textOf), project.settings.tts_target_language);
  return {
    ...first,
    enabled: items.some((s) => s.enabled),
    end_seconds: Math.max(...items.map((s) => s.end_seconds)),
    source_text: join(items.map((s) => s.source_text), project.source_language),
    target_text: text,
    zh_text: text,
    tts_file: null,
    tts_url: null,
    tts_candidates: [],
  };
}

async function merge() {
  let items = ready();
  const all = state.project.sentences;
  const from = all.indexOf(items[0]);
  if (items.length === 1) items = all.slice(from, from + 2);
  if (items.length < 2) throw new Error(t('后面没有句子可以合并'));
  if (all[from + items.length - 1] !== items.at(-1)) throw new Error(t('只能合并相邻的句子'));
  const joined = mergeSentences(items, state.project);
  await replaceList([...all.slice(0, from), joined, ...all.slice(from + items.length)], joined.id);
}

// The break closest to the wanted share of a text: after punctuation if there is any near it.
export function splitText(text, ratio, exact = null) {
  if (exact !== null) return [text.slice(0, exact).trim(), text.slice(exact).trim()];
  const wanted = text.length * ratio;
  let best = Math.round(wanted), distance = Math.max(3, text.length * 0.3);
  for (let i = 1; i < text.length; i += 1) {
    if (!BREAKS.test(text[i - 1]) || BREAKS.test(text[i]) || Math.abs(i - wanted) >= distance) continue;
    best = i;
    distance = Math.abs(i - wanted);
  }
  return [text.slice(0, best).trim(), text.slice(best).trim()];
}

export function splitSentence(sentence, { at = null, cursor = null } = {}) {
  const { start_seconds: start, end_seconds: end } = sentence;
  const length = end - start;
  if (length < SHORTEST * 2) throw new Error(t('这一句太短，不能再拆'));
  const text = textOf(sentence);
  const shares = { source_text: sentence.source_text, zh_text: text };
  const written = cursor && cursor.offset > 0 && cursor.offset < shares[cursor.field].length;
  const heard = at !== null && at > start + SHORTEST && at < end - SHORTEST;
  const ratio = heard ? (at - start) / length : written ? cursor.offset / shares[cursor.field].length : 0.5;
  const middle = Number(Math.max(start + SHORTEST, Math.min(end - SHORTEST, heard ? at : start + length * ratio)).toFixed(2));
  const share = (field) => splitText(shares[field], ratio, written && cursor.field === field ? cursor.offset : null);
  const [sourceA, sourceB] = share('source_text');
  const [textA, textB] = share('zh_text');
  const clean = { tts_file: null, tts_url: null, tts_candidates: [] };
  return [
    { ...sentence, ...clean, end_seconds: middle, source_text: sourceA, target_text: textA, zh_text: textA },
    { ...sentence, ...clean, id: newId(), start_seconds: middle, source_text: sourceB, target_text: textB, zh_text: textB },
  ];
}

async function split() {
  const [sentence] = ready();
  const cursor = caret?.id === sentence.id ? caret : null;
  const parts = splitSentence(sentence, { at: position(), cursor });
  if (parts.some((part) => !part.source_text && !part.target_text)) throw new Error(t('没有文字可以分给后一句'));
  const all = state.project.sentences;
  const index = all.indexOf(sentence);
  caret = null;
  await replaceList([...all.slice(0, index), ...parts, ...all.slice(index + 1)], sentence.id);
}

async function insert() {
  if (projectBusy()) throw new Error(t('请等当前任务结束后再操作。'));
  const all = state.project.sentences;
  const index = all.findIndex((s) => s.id === state.selected);
  const start = all[index]?.end_seconds || 0;
  const limit = all[index + 1]?.start_seconds ?? state.project.source.duration_seconds;
  const end = Number(Math.min(limit, start + 2).toFixed(2));
  if (end - start < SHORTEST) throw new Error(t('这里没有空位，先把前后的时间错开'));
  const id = newId();
  const text = t('新句子');
  const added = { ...blank, id, start_seconds: start, end_seconds: end, source_text: '', target_text: text, zh_text: text, status: 'translated' };
  await replaceList([...all.slice(0, index + 1), added, ...all.slice(index + 1)], id);
  revealSentence(id, 'source_text');
}

export async function deleteSelection() {
  const items = ready();
  const all = state.project.sentences;
  const gone = new Set(items.map((s) => s.id));
  const next = all.filter((s) => !gone.has(s.id));
  const near = all.slice(all.indexOf(items[0])).find((s) => !gone.has(s.id)) || next.at(-1);
  await replaceList(next, near?.id || '');
}

async function toggleEnabled() {
  const items = ready();
  const enabled = !items.some((s) => s.enabled);
  const ids = new Set(items.map((s) => s.id));
  await replaceList(state.project.sentences.map((s) => (ids.has(s.id) ? { ...s, enabled } : s)), state.selected);
}

async function useAsReference() {
  const [sentence] = ready();
  await setReference(sentence.id);
}

export async function setReference(id) {
  await flushSaves();
  const sentence = find(id);
  const { project } = await api('projects/reference', {
    project: state.project.manifest,
    revision: state.project.revision,
    sentence: id,
    text: sentence.source_text,
    start: sentence.start_seconds,
    end: sentence.end_seconds,
  });
  state.project = project;
  hooks.renderProject();
}

const runOn = (kind, extra) => async () => {
  await startTask(kind, { sentence_ids: ready().map((s) => s.id), ...extra });
  hooks.renderProject();
};

export function syncSelectionButtons() {
  const items = selection();
  const busy = projectBusy();
  const none = busy || !items.length;
  for (const id of ['mergeSentences', 'splitSentence', 'addSentence', 'deleteSentence', 'toggleSentence', 'batchSpeakerBtn']) $(`#${id}`).disabled = none;
  $('#addSentence').disabled = busy;
  $('#splitSentence').disabled = none || items.length > 1;
  $('#openSentence').disabled = !items.length;
  $('#retranslateSelected').disabled = none || !items.some((s) => s.source_text);
  const speakable = items.some((s) => s.enabled && textOf(s));
  $('#redubSelected').disabled = none || !speakable;
  $('#tryDub').disabled = none || !speakable;
  for (const id of ['sentenceReference', 'useReference']) $(`#${id}`).disabled = none || items.length > 1;
  $('#toggleSentence').textContent = t(items.some((s) => s.enabled) ? '不处理' : '恢复处理');
}

export function initializeSentenceOps(editorHooks) {
  hooks = editorHooks;
  const actions = {
    mergeSentences: merge,
    splitSentence: split,
    addSentence: insert,
    deleteSentence: deleteSelection,
    toggleSentence: toggleEnabled,
    sentenceReference: useAsReference,
    useReference: useAsReference,
    retranslateSelected: runOn('translate'),
    redubSelected: runOn('synthesize', { force: true }),
    tryDub: runOn('synthesize', { force: true }),
  };
  for (const [id, action] of Object.entries(actions)) $(`#${id}`).onclick = guard(action);
  // Pressing a toolbar button ends the edit, so the place of the cursor is noted before.
  document.addEventListener('focusout', (event) => {
    const cell = event.target.closest?.('#rows [data-row-field="source_text"],#rows [data-row-field="zh_text"]');
    if (!cell) return;
    const range = window.getSelection();
    caret = range?.anchorNode && cell.contains(range.anchorNode)
      ? { id: cell.closest('tr').dataset.sentence, field: cell.dataset.rowField, offset: range.anchorOffset }
      : null;
  });
  window.addEventListener('sentence-selected', syncSelectionButtons);
}
