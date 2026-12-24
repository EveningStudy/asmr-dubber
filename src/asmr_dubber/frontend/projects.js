import { $, $$, state, api, esc, t, icon, enqueueSave, flushSaves, guard, projectBusy, startTask, stopAllAudio } from './session.js';
import { renderForms, saveParameters } from './forms.js';
import { renderProduct } from './presets.js';
import { matchesRowFilter } from './project_revise.js';
import { renderTranslationPanels, initializeTranslation } from './project_translation.js';
import { transcriptDialog, referenceDialog, reviewDialog } from './project_dialogs.js';
import { initializeReview } from './project_review.js';
import { followStage, initializeSteps, refreshSteps, runStep } from './project_steps.js';
import { SPEAKER_BUSY_CONTROLS, renderSpeakerFilter, renderSpeakerVoices, initializeSpeakerVoices } from './speaker_voices.js';
import { initializePlayer, pause, playClip, playSentence, renderPlayer } from './player.js';
import { clearTiming } from './dub_timing.js';
import { clearWaveformCache, initializeWaveform, refreshWaveform, toggleTiming } from './timing_panel.js';
import { initializeSentencePanel, parseTime, renderSentencePanel, showSentence } from './sentence_panel.js';
import { deleteSelection, initializeSentenceOps, syncSelectionButtons } from './sentence_ops.js';
import { initializeReference, renderReference } from './reference.js';
import {
  commitSentenceEdit, commitTimes, initializeSentenceEditor, redoEdit, refreshRowUI, refreshStates, renderVirtualRows,
  resetEditorHistory, revealSentence, selection, selectSentence, syncUndoButtons, undoEdit,
} from './sentence_editor.js';

const BUSY_CONTROLS = [
  '[data-task],#translateAll,#synthesizeAll,#runAll,#exportProject,#reviseTranslations,#restoreBackup,#restoreTranslations',
  '#compressTooLong,#disableFailed,#importTranscript,[data-import-transcript],#showReview,#changeReference,#referenceList input',
  '#rows input[type="checkbox"],#rows select,#sentencePanel :is(input,select)',
  '#sentencePanel :is([data-candidates],[data-take],[data-regenerate],[data-retranslate],[data-compress],[data-keep-original])',
  '#revisionProposals [data-proposal],#revisionProposals [data-proposal-all]',
  '#project .schema :is(input,select,textarea,button),#project .presetbox button,#product',
  SPEAKER_BUSY_CONTROLS,
].join(',');
const filteredSentences = () => (state.project ? state.project.sentences.filter(matchesRowFilter) : []);

export function syncProjectControls() {
  if (!state.project) return;
  const busy = projectBusy();
  $$(BUSY_CONTROLS).forEach((node) => { node.disabled = busy; });
  $$('#rows [data-row-field="source_text"],#rows [data-row-field="zh_text"]').forEach((cell) => {
    cell.setAttribute('contenteditable', String(!busy));
  });
  syncUndoButtons();
  syncSelectionButtons();
}

export async function openProject(manifest) {
  await flushSaves({ ignoreError: true });
  stopAllAudio();
  const project = await api('projects/get', { project: manifest });
  const again = state.project?.manifest === project.manifest;
  state.project = project;
  if (!again) {
    resetEditorHistory();
    clearTiming();
    clearWaveformCache();
    Object.assign(state, { filter: 'all', speakerFilter: 'all', picked: new Set(), selected: project.sentences[0]?.id || '', playing: '' });
    $('#search').value = '';
    $('#filters').value = 'all';
    $('.tablebox').scrollTop = 0;
    toggleTiming(false);
    showSentence(false);
  }
  $('#saveState').textContent = '';
  window.dispatchEvent(new CustomEvent('navigate', { detail: { page: 'project' } }));
  if (!again) window.dispatchEvent(new CustomEvent('set-step', { detail: firstOpenStep(project) }));
  renderProject();
}

// The step where the work was left: the one its next action belongs to.
function firstOpenStep(project) {
  const lines = project.sentences.filter((s) => s.enabled);
  if (!lines.length) return 1;
  if (!lines.some((s) => s.tts_file)) return lines.some((s) => s.target_text) ? 2 : 1;
  return Object.keys(project.outputs).length ? 4 : 3;
}

const AUDIO = /audio|stem|output_file/;
// File names carry the models and settings; the list only has to tell the files apart.
const OUTPUT_NAMES = {
  output_file: '成品', chinese_stem_file: '配音轨', output_video_file: '视频',
  subtitle_srt_file: '字幕 SRT', subtitle_lrc_file: '字幕 LRC', subtitle_video_file: '字幕视频',
};
function renderOutputs(project) {
  const files = Object.entries(project.outputs);
  $('#outputsBox').hidden = !files.length;
  // Played by the page itself: an <audio> bar for every file would crowd the narrow column.
  $('#outputs').innerHTML =
    files
      .map(([key, item]) => {
        const play = AUDIO.test(key) ? `<button type="button" class="btn quiet icon" data-play-url="${esc(item.url)}" aria-label="${t('播放')}">${icon('play')}</button>` : '';
        return `<div class="out"><span class="grow clip" title="${esc(item.name)}">${t(OUTPUT_NAMES[key])}</span>${play}<a class="btn quiet icon" href="${esc(item.url)}" download="${esc(item.name)}" aria-label="${t('另存')}">${icon('save')}</a></div>`;
      })
      .join('') + `<button type="button" class="btn wide" id="openOutputs">${t('打开文件夹')}</button>`;
}

export function renderProject() {
  if (!state.project) return;
  const { project } = state;
  if (!project.sentences.some((s) => s.id === state.selected)) state.selected = project.sentences[0]?.id || '';
  $('#projectName').textContent = project.title;
  $('#projectName').title = project.title;
  renderTranslationPanels(project);
  renderSpeakerFilter(project);
  renderSpeakerVoices(project);
  renderReference(project);
  renderOutputs(project);
  renderProduct(project);
  renderRows();
  renderForms();
  renderPlayer(project);
  renderSentencePanel();
  refreshSteps();
  refreshWaveform();
  syncProjectControls();
}

function renderRows() {
  const sentences = filteredSentences();
  renderVirtualRows(sentences, state.selected, { force: true });
  $('#sentences').hidden = !state.project.sentences.length;
}

// Task news: progress, a finished step, the lines that are being worked on.
let wasBusy = false;
export function projectTasksChanged() {
  if (!state.project) return;
  followStage();
  refreshSteps();
  refreshStates();
  const busy = projectBusy();
  if (busy !== wasBusy) renderSentencePanel();
  wasBusy = busy;
  syncProjectControls();
}

function saveRows(only = null, dubs = []) {
  const rows = state.project.sentences.map((s) => [
    s.id, s.enabled, s.start_seconds, s.end_seconds, s.source_text, s.target_text ?? s.zh_text ?? '',
    s.original_audio_enabled === null ? 'default' : s.original_audio_enabled ? 'on' : 'off',
    s.original_audio_gain_db, s.chinese_audio_enabled, s.chinese_audio_gain_db, s.speaker_id || '',
  ]);
  return enqueueSave(async () => {
    const { project } = state;
    const result = await api(only ? 'projects/sentence' : 'projects/table', {
      project: project.manifest,
      ...(only ? { row: rows.find((row) => row[0] === only) } : { rows }),
      revision: project.revision,
      dubs,
    });
    if (!only) {
      // Merged, split and new lines come back with what the server derived for them.
      Object.assign(project, result);
      return;
    }
    project.revision = result.revision;
    project.settings = result.settings;
    project.outputs = result.outputs;
    // The finished mix can still be played while lines are being corrected; it is marked as old.
    if (!result.outputs.output_file) for (const track of project.compare_tracks || []) if ('stale' in track) track.stale = true;
    if (result.speaker_profiles) project.speaker_profiles = result.speaker_profiles;
    if (result.deleted) {
      project.sentences = project.sentences.filter((s) => s.id !== only);
      renderProject();
    } else if (result.row) {
      const local = project.sentences.find((s) => s.id === only);
      if (local) Object.assign(local, result.row);
      project.sentences.sort((a, b) => a.start_seconds - b.start_seconds || a.end_seconds - b.end_seconds || a.id.localeCompare(b.id));
    }
  });
}

function refreshSentence(id) {
  refreshRowUI(id);
  refreshSteps();
  renderTranslationPanels(state.project);
  renderOutputs(state.project);
  renderPlayer(state.project);
  if (id !== state.selected) return;
  renderSentencePanel();
  refreshWaveform();
}

function filterChanged() {
  $('.tablebox').scrollTop = 0;
  renderRows();
  syncProjectControls();
}

function locate(id) {
  if (!state.project?.sentences.some((s) => s.id === id)) return;
  if (!filteredSentences().some((s) => s.id === id)) {
    Object.assign(state, { filter: 'all', speakerFilter: 'all' });
    $('#search').value = '';
    $('#filters').value = 'all';
    $('#speakerFilter').value = 'all';
  }
  selectSentence(id);
  revealSentence(id);
}

const ORIGINAL = { default: null, on: true, off: false };
function readField(node, key) {
  if (node.type === 'checkbox') return node.checked;
  if (key === 'original_audio_enabled') return ORIGINAL[node.value];
  if (key.endsWith('_seconds')) return parseTime(node.value);
  if (key !== 'speaker_id') return Number(node.value) || 0;
  if (node.value !== '__new__') return node.value.trim() || null;
  const name = (window.prompt(t('新的说话人，例如 S03 或 旁白'), '') || '').trim();
  if (name.length > 32) throw new Error(t('说话人编号不能超过 32 个字符。'));
  return name || undefined;
}

export function initializeProjects() {
  window.addEventListener('project-changed', renderProject);
  $('#search').oninput = filterChanged;
  $('#filters').onchange = () => {
    state.filter = $('#filters').value;
    filterChanged();
  };
  $('#importTranscript').onclick = guard(() => transcriptDialog());
  $('#changeReference').onclick = guard(() => referenceDialog());
  $('#showReview').onclick = guard(reviewDialog);
  $('#openProjectFolder').onclick = guard(() => api('projects/open', { project: state.project.manifest }));
  $('#undoSentence').onclick = guard(undoEdit);
  $('#redoSentence').onclick = guard(redoEdit);
  initializeTranslation({ saveRows, renderProject, selection });
  initializeReview({ save: saveRows, render: renderProject });
  initializeSteps();
  initializePlayer();
  initializeReference();
  initializeSpeakerVoices({ saveRows, renderProject, filterChanged, playClip });
  initializeSentenceEditor({ filteredSentences, saveRows, renderProject, refreshSentence, syncBusy: syncProjectControls, deleteSelection });
  initializeSentenceOps({ saveRows, renderProject });
  initializeSentencePanel({ closeTiming: () => toggleTiming(false) });
  initializeWaveform({
    commitTimes,
    select: (id) => {
      selectSentence(id, { move: false });
      revealSentence(id);
    },
    saveSetting: (changes) => saveParameters(changes, 'proj'),
  });
  window.addEventListener('locate-sentence', (event) => locate(event.detail));
  window.addEventListener('timing-changed', refreshStates);
  window.addEventListener('sentence-selected', () => refreshWaveform({ follow: true }));
  document.addEventListener(
    'click',
    guard(async (event) => {
      const open = event.target.closest('[data-open]');
      if (open) { await openProject(open.dataset.open); return; }
      if (event.target.closest('[data-import-transcript]')) { transcriptDialog(); return; }
      const task = event.target.closest('[data-task]');
      if (task) { await runStep(task.dataset.task); return; }
      const review = event.target.closest('[data-review-task]');
      if (review) {
        await startTask(review.dataset.reviewTask, { window: $('#reviewWindow').value, candidate: $('#reviewCandidate').value });
        $('#dialog').classList.remove('on');
        return;
      }
      const clip = event.target.closest('[data-play-url]');
      if (clip) { await playClip(clip.dataset.playUrl); return; }
      if (event.target.closest('#openOutputs')) {
        await api('projects/open', { project: state.project.manifest, output: true });
        return;
      }
      const row = event.target.closest('tr[data-sentence]');
      if (!row) return;
      const id = row.dataset.sentence;
      const play = event.target.closest('[data-play-source]');
      if (play && state.playing === id) { pause(); return; }
      if (play || event.target.closest('[data-show-sentence]')) selectSentence(id, { move: !play });
      if (play) await playSentence(state.project.sentences.find((s) => s.id === id));
      else if (event.target.closest('[data-show-sentence]')) showSentence();
      else if (event.ctrlKey || event.metaKey || event.shiftKey) selectSentence(id, { toggle: !event.shiftKey, extend: event.shiftKey });
      else if (state.selected !== id || state.picked.size) selectSentence(id);
    }),
  );
  // Picking rows with Shift must not select their text as well.
  $('#rows').addEventListener('mousedown', (event) => {
    if (event.shiftKey || event.ctrlKey || event.metaKey) event.preventDefault();
  });
  document.addEventListener(
    'focusout',
    guard(async (event) => {
      if (projectBusy()) return;
      const key = event.target.dataset.rowField;
      if (!key || !['source_text', 'zh_text'].includes(key)) return;
      const tr = event.target.closest('tr');
      if (!tr) return;
      const sentence = state.project.sentences.find((s) => s.id === tr.dataset.sentence);
      if (!sentence) return;
      const prevVal = key === 'zh_text' ? (sentence.target_text ?? sentence.zh_text ?? '') : sentence[key];
      const nextVal = event.target.textContent;
      if (prevVal !== nextVal) await commitSentenceEdit(sentence, { [key]: prevVal }, { [key]: nextVal });
    }),
  );
  document.addEventListener(
    'change',
    guard(async (event) => {
      if (projectBusy()) return;
      const node = event.target,
        key = node.dataset.detail || node.dataset.rowField;
      if (!key || ['source_text', 'zh_text'].includes(key)) return;
      const id = node.dataset.detail ? state.selected : node.closest('tr').dataset.sentence;
      const sentence = state.project.sentences.find((s) => s.id === id);
      if (!sentence) return;
      let value;
      try {
        value = readField(node, key);
        if (key.endsWith('_seconds')) {
          const times = { ...sentence, [key]: value };
          if (times.end_seconds - times.start_seconds < 0.05) throw new Error(t('结束要晚于开始'));
        }
      } catch (error) {
        node.blur();
        renderProject();
        throw error;
      }
      if (value === undefined || value === sentence[key]) {
        renderProject();
        return;
      }
      const refresh = ['enabled', 'speaker_id', 'start_seconds', 'end_seconds'].includes(key);
      await commitSentenceEdit(sentence, { [key]: sentence[key] }, { [key]: value }, { refresh });
    }),
  );
}
