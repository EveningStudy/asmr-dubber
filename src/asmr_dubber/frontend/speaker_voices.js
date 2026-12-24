import {
  $, state, api, esc, t, icon, clock, options, field, dialog, segment, chosen, chooseFile, upload, startTask, guard, isActive,
  projectBusy, flushSaves,
} from './session.js';
import { recordListUndo, selection, speakersOf } from './sentence_editor.js';

export const SPEAKER_BUSY_CONTROLS = '#batchSpeakerBtn,[data-spk-edit],[data-spk-reset]';
const LANGUAGES = [['跟随作品', 'auto'], ['日语', 'ja'], ['英语', 'en'], ['中文', 'zh']];

const speakerOf = (sentence) => (sentence.speaker_id || '').trim();

// The speaker column and its filter only appear in works that tell speakers apart.
export function renderSpeakerFilter(project) {
  const filter = $('#speakerFilter');
  const used = new Set((project.sentences || []).map(speakerOf));
  const known = speakersOf(project).filter((name) => used.has(name));
  const visible =
    known.length > 0 || Object.keys(project.speaker_references || {}).length > 0 || Boolean(project.settings?.asr_diarize_speakers);
  filter.hidden = !visible;
  $('#batchSpeakerBtn').hidden = !visible;
  $('#sentences').classList.toggle('multi', visible);
  const choices = [[t('说话人'), 'all'], ...known.map((name) => [name, name])];
  if (used.has('') && known.length) choices.push([t('未标注'), '__none__']);
  if (!visible || !choices.some(([, value]) => value === state.speakerFilter)) state.speakerFilter = 'all';
  filter.innerHTML = choices
    .map(([label, value]) => `<option value="${esc(value)}"${value === state.speakerFilter ? ' selected' : ''}>${esc(label)}</option>`)
    .join('');
}

const lineAt = (id) => {
  const sentence = state.project.sentences.find((s) => s.id === id);
  return sentence ? clock(sentence.start_seconds) : t('没有合适的句子');
};

export function renderSpeakerVoices(project) {
  const box = $('#speakerVoicesSection');
  const profiles = project?.speaker_profiles || [];
  const clones = state.boot?.choices?.tts?.[project?.settings?.tts_backend]?.reference !== false;
  const show = clones && (profiles.length >= 2 || profiles.some((p) => p.mode !== 'auto'));
  box.hidden = !show;
  box.innerHTML = '';
  if (!show) return;
  const off = projectBusy() ? ' disabled' : '';
  const rows = profiles.map((p) => {
    const id = esc(p.speaker_id);
    const voice = p.mode === 'external' ? p.audio_name || p.audio_path : lineAt(p.sentence_id);
    const playable = p.mode === 'external' ? Boolean(p.audio_url) : Boolean(p.sentence_id);
    return `<div class="spk-row"><b>${id}</b><span class="clip" title="${esc(voice)}">${esc(voice)}</span><button type="button" class="btn quiet icon" data-spk-audition="${id}" aria-label="${t('试听')}"${playable ? '' : ' disabled'}>${icon('play')}</button><button type="button" class="btn small" data-spk-edit="${id}"${off}>${t('更换')}</button>${
      p.mode !== 'auto' ? `<button type="button" class="link reset" data-spk-reset="${id}"${off}>${t('恢复自动')}</button>` : ''
    }</div>`;
  });
  box.innerHTML = `<h3>${t('参考声音')}</h3>${rows.join('')}`;
}

async function sentencePreview(sentence, active) {
  const { manifest: project, revision } = state.project;
  const task = await startTask('preview_reference', { project, revision, sentence }, false);
  for (;;) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    if (!active()) return '';
    const latest = await api('tasks/get', { identifier: task.id });
    if (!isActive(latest)) return latest.result?.url || '';
  }
}

async function saveReference(profile, wanted) {
  await flushSaves();
  const latest = await api('projects/get', { project: state.project.manifest });
  const result = await api('projects/speaker-reference', {
    project: latest.manifest,
    revision: latest.revision,
    speaker_id: profile.speaker_id,
    ...wanted,
  });
  state.project = result.project;
  window.dispatchEvent(new Event('project-changed'));
}

export async function speakerReferenceDialog(profile) {
  let external = profile.mode === 'external' && profile.audio_path
    ? { path: profile.audio_path, name: profile.audio_name, url: profile.audio_url }
    : null;
  dialog(
    t('{speaker} 的参考声音', { speaker: profile.speaker_id }),
    field('来源', segment('spkMode', [['自动', 'auto'], ['选一句', 'project_sentence'], ['外部音频', 'external']], profile.mode)) +
      `<div data-mode="project_sentence">${field('句子', `<select id="spkRefSentence">${options(profile.choices || [], profile.sentence_id || '')}</select>`)}</div>` +
      `<div data-mode="external">${field('音频', `<span class="control"><span class="grow clip" id="spkExternalName">${esc(external?.name || '')}</span><button type="button" class="btn" id="spkPickExternal">${t('选择文件')}</button></span>`)}` +
      `<details class="more"><summary>${t('更多')}</summary>${field('音频里的话', `<input type="text" id="spkExternalText" value="${esc(profile.text || '')}">`)}${field('音频语言', `<select id="spkExternalLang">${options(LANGUAGES, profile.language || 'auto')}</select>`)}</details></div>` +
      '<audio id="spkRefPreview" controls preload="none"></audio>',
    '采用',
    async () => {
      const mode = chosen('spkMode');
      if (mode === 'external' && !external) throw new Error(t('先选一个音频'));
      await saveReference(profile, {
        mode,
        ...(mode === 'project_sentence' && { sentence: $('#spkRefSentence').value }),
        ...(mode === 'external' && {
          external: external.path, external_name: external.name, text: $('#spkExternalText').value, language: $('#spkExternalLang').value,
        }),
      });
    },
  );
  const player = $('#spkRefPreview');
  let turn = 0;
  const sync = async () => {
    const mode = chosen('spkMode');
    for (const box of $('#dialogBody').querySelectorAll('[data-mode]')) box.hidden = box.dataset.mode !== mode;
    const mine = ++turn;
    const active = () => mine === turn && player.isConnected && $('#dialog').classList.contains('on');
    const sentence = mode === 'project_sentence' ? $('#spkRefSentence').value : profile.auto_sentence_id;
    const url = mode === 'external' ? external?.url : sentence ? await sentencePreview(sentence, active) : '';
    if (!active()) return;
    if (url) player.src = url;
    else player.removeAttribute('src');
  };
  $('[data-segment="spkMode"]').addEventListener('segment', guard(sync));
  $('#spkRefSentence').onchange = guard(sync);
  $('#spkPickExternal').onclick = guard(async () => {
    const file = await chooseFile('audio/*');
    if (!file) return;
    const uploaded = await upload(file);
    external = { path: uploaded.path, name: file.name, url: uploaded.url };
    $('#spkExternalName').textContent = file.name;
    await sync();
  });
  await sync();
}

function speakerDialog(hooks) {
  const items = selection();
  if (!items.length) throw new Error(t('先选一句'));
  const names = speakersOf(state.project);
  dialog(
    '改说话人',
    field(t('{count} 句改为', { count: items.length }), `<input type="text" id="newSpeaker" list="speakerNames" maxlength="32" value="${esc(speakerOf(items[0]))}" placeholder="S01"><datalist id="speakerNames">${names.map((name) => `<option value="${esc(name)}">`).join('')}</datalist>`),
    '保存',
    async () => {
      if (projectBusy()) throw new Error(t('请等当前任务结束后再操作。'));
      await flushSaves();
      const target = $('#newSpeaker').value.trim() || null;
      const ids = new Set(items.map((s) => s.id));
      const before = state.project.sentences;
      const next = before.map((s) =>
        ids.has(s.id) && (s.speaker_id || null) !== target
          ? { ...s, speaker_id: target, tts_file: null, tts_url: null, tts_candidates: [] }
          : s,
      );
      recordListUndo(before, next, state.selected, state.selected);
      state.project.sentences = next;
      await hooks.saveRows();
      hooks.renderProject();
    },
  );
  $('#newSpeaker').select();
}

export function initializeSpeakerVoices(hooks) {
  const profileOf = (id) => (state.project?.speaker_profiles || []).find((p) => p.speaker_id === id);
  let turn = 0;
  $('#speakerFilter').onchange = () => {
    state.speakerFilter = $('#speakerFilter').value || 'all';
    hooks.filterChanged();
  };
  $('#batchSpeakerBtn').onclick = guard(() => speakerDialog(hooks));
  $('#speakerVoicesSection').addEventListener(
    'click',
    guard(async (event) => {
      const { spkAudition, spkEdit, spkReset } = event.target.closest('button')?.dataset || {};
      const profile = profileOf(spkAudition || spkEdit || spkReset);
      if (!profile) return;
      if (spkEdit) await speakerReferenceDialog(profile);
      if (spkReset) await saveReference(profile, { mode: 'auto' });
      if (!spkAudition) return;
      const mine = ++turn;
      const url = profile.mode === 'external' ? profile.audio_url : await sentencePreview(profile.sentence_id, () => mine === turn);
      if (url) await hooks.playClip(url);
    }),
  );
}
