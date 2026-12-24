import { $, state, t, icon, clock, options, field, guard, projectBusy } from './session.js';
import { problemsHTML, takesHTML, textOf } from './project_review.js';
import { speakerOptions, speakersOf } from './sentence_editor.js';
import { timingShown } from './timing_panel.js';

// The settings of the selected sentence. They take the place of the step's settings while the
// timing lanes are open, or when they are asked for from the table.
let asked = false;

export const panelShown = () => Boolean(state.selected) && (asked || timingShown());
const selected = () => state.project?.sentences.find((s) => s.id === state.selected);

// 12:09.50, and back from whatever people type: 729.5, 12:9.5 or 1:02:09.5
export const timeText = (seconds) => `${clock(seconds)}.${String(Math.round((seconds % 1) * 100) % 100).padStart(2, '0')}`;
export function parseTime(text) {
  const parts = String(text).replaceAll('：', ':').split(':').map((part) => (part.trim() ? Number(part) : NaN));
  if (parts.length > 3 || parts.some((part) => !Number.isFinite(part) || part < 0)) throw new Error(t('时间写成 12:09.5 这样'));
  return Number(parts.reduce((sum, part) => sum * 60 + part, 0).toFixed(2));
}

const originalKey = (sentence) => (sentence.original_audio_enabled == null ? 'default' : sentence.original_audio_enabled ? 'on' : 'off');


export function renderSentencePanel() {
  const box = $('#sentencePanel');
  const sentence = selected();
  const open = panelShown() && Boolean(sentence);
  box.hidden = !open;
  $('.side').classList.toggle('one', open);
  if (!open) return;
  // Someone typing a time keeps the box; the new values come with the next change.
  if (box.contains(document.activeElement) && document.activeElement.matches('input') && box.dataset.sentence === sentence.id) return;
  box.dataset.sentence = sentence.id;
  const off = projectBusy() ? ' disabled' : '';
  const time = (key) => `<input type="text" class="num" data-detail="${key}" value="${timeText(sentence[key])}"${off}>`;
  const gain = (key) => `<span class="numf"><input type="number" step="0.5" min="-60" max="12" data-detail="${key}" value="${sentence[key] || 0}"${off}>dB</span>`;
  const toggle = (key, value) => `<input type="checkbox" data-detail="${key}"${value ? ' checked' : ''}${off}>`;
  box.innerHTML =
    `<div class="panel-head"><span class="num">${clock(sentence.start_seconds)}</span><button type="button" class="btn quiet icon" id="closeSentence" aria-label="${t('关闭')}">${icon('close')}</button></div>` +
    problemsHTML(sentence) +
    field('开始', time('start_seconds')) +
    field('结束', time('end_seconds')) +
    (textOf(sentence) ? field('配音', takesHTML(sentence)) : '') +
    field('配音音量', gain('chinese_audio_gain_db')) +
    field('原声', `<select data-detail="original_audio_enabled"${off}>${options([['自动', 'default'], ['保留', 'on'], ['去掉', 'off']], originalKey(sentence))}</select>`) +
    field('原声音量', gain('original_audio_gain_db')) +
    field('说话人', `<select data-detail="speaker_id"${off}>${speakerOptions(speakersOf(state.project), sentence.speaker_id || '')}</select>`) +
    field('播放配音', toggle('chinese_audio_enabled', sentence.chinese_audio_enabled)) +
    field('处理这一句', toggle('enabled', sentence.enabled));
}

export function showSentence(open = true) {
  asked = open;
  renderSentencePanel();
}

export function initializeSentencePanel({ closeTiming }) {
  $('#openSentence').onclick = () => showSentence();
  $('#sentencePanel').addEventListener('click', (event) => {
    if (!event.target.closest('#closeSentence')) return;
    if (timingShown()) closeTiming();
    showSentence(false);
  });
  // A step from the header goes back to its settings.
  $('#steps').addEventListener('click', () => {
    if (!asked) return;
    asked = false;
    renderSentencePanel();
  });
  for (const name of ['sentence-selected', 'timing-toggled']) window.addEventListener(name, guard(renderSentencePanel));
  window.addEventListener('sentence-dragged', () => {
    const sentence = selected();
    for (const key of ['start_seconds', 'end_seconds']) {
      const input = $(`#sentencePanel [data-detail="${key}"]`);
      if (input && sentence) input.value = timeText(sentence[key]);
    }
  });
}
