import {
  $, state, api, esc, t, clock, fileName, options, field, dialog, segment, chosen, chooseFile, upload, startTask, guard, isActive, localize,
} from './session.js';
import { textOf } from './project_review.js';

const LANGUAGES = [['跟随作品', 'auto'], ['日语', 'ja'], ['英语', 'en'], ['中文', 'zh']];
const TIMING = { estimate: '按字数估算时间', qwen: '用 Qwen3 对齐时间', script_review: '先识别，再按台本校对' };

export function transcriptDialog(kind = 'source') {
  let file = null;
  dialog(
    '导入字幕或台本',
    field('内容', segment('scriptKind', [['原文', 'source'], ['译文', 'zh']], kind)) +
      field('文件', `<span class="control"><span class="grow clip muted" id="transcriptFilename">SRT, VTT, ASS, LRC, TXT</span><button type="button" class="btn" id="pickTranscript">${t('选择文件')}</button></span>`) +
      '<textarea id="pastedTranscript" rows="6" data-placeholder="或者粘贴在这里"></textarea>' +
      `<div id="plainTimingField">${field('没有时间时', '<select id="plainTiming"></select>')}</div>`,
    '导入',
    async () => {
      const text = $('#pastedTranscript').value;
      if (!file && !text.trim()) throw new Error(t('先选文件或粘贴台本'));
      const kind = chosen('scriptKind');
      // Text in the other language is kept; the same language and finished dubs are replaced.
      const replaced = state.project.sentences.some((s) => s.tts_file || (textOf(s) && (kind === 'zh' || s.source_text)));
      if (replaced && !window.confirm(t('导入会替换现有的句子和配音，不能撤销。继续吗？'))) return;
      await startTask('import', { file: file?.path || null, text, script_kind: chosen('scriptKind'), timing: $('#plainTiming').value });
    },
  );
  const refreshTiming = () => {
    const available = state.boot.choices.transcript_timing[chosen('scriptKind')];
    const current = $('#plainTiming').value;
    $('#plainTiming').innerHTML = options(
      available.map((value) => [TIMING[value], value]),
      available.includes(current) ? current : available.at(-1),
    );
  };
  $('[data-segment="scriptKind"]').addEventListener('segment', refreshTiming);
  refreshTiming();
  $('#pickTranscript').onclick = guard(async () => {
    const picked = await chooseFile('.srt,.vtt,.ass,.lrc,.txt');
    if (!picked) return;
    file = await upload(picked);
    $('#transcriptFilename').textContent = picked.name;
    // Subtitles bring their own times.
    $('#plainTimingField').hidden = !/\.txt$/i.test(picked.name);
  });
}

async function previewReference(project, sentence, active) {
  const task = await startTask('preview_reference', { project: project.manifest, revision: project.revision, sentence }, false);
  for (;;) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    if (!active()) return '';
    const latest = await api('tasks/get', { identifier: task.id });
    if (!isActive(latest)) return latest.result?.url || '';
  }
}

// An outside voice for the open work; for a work in the queue also one of its own sentences.
export async function referenceDialog(manifest = state.project.manifest, batch = false) {
  const [project, choices] = await Promise.all([
    api('projects/get', { project: manifest }),
    batch ? api('projects/references', { project: manifest }) : { recommended: [], selected: '' },
  ]);
  const { settings } = project;
  let external = project.reference_external && project.external_reference_url
    ? { path: settings.tts_external_reference_audio, url: project.external_reference_url }
    : null;
  const order = [...choices.recommended, ...project.sentences.map((s) => s.id)];
  const lines = [...new Set(order)].map((id) => project.sentences.find((s) => s.id === id)).filter(Boolean);
  const label = (s) => `${clock(s.start_seconds)}  ${(s.end_seconds - s.start_seconds).toFixed(1)} ${t('秒')}  ${s.source_text.slice(0, 30)}`;
  dialog(
    batch ? '选参考句' : '外部参考音频',
    (batch ? field('作品里的', `<select id="referenceSentence">${lines.map((s) => `<option value="${esc(s.id)}"${s.id === choices.selected ? ' selected' : ''}>${esc(label(s))}</option>`).join('')}</select>`) : '') +
      field(batch ? '外部音频' : '音频', `<span class="control"><span class="grow clip" id="referenceFileName">${esc(fileName(external?.path))}</span><button type="button" class="btn" id="pickReference">${t('选择文件')}</button></span>`) +
      '<audio id="referencePreview" controls preload="none"></audio>' +
      (batch ? `<label class="check"><input type="checkbox" id="referenceApplyQueue">${t('排队的作品都用它')}</label>` : '') +
      `<details class="more"><summary>${t('更多')}</summary>${field('音频里的话', `<textarea id="referenceText" rows="2">${esc(external ? settings.tts_external_reference_text : '')}</textarea>`)}${field('音频语言', `<select id="referenceLanguage">${options(LANGUAGES, settings.tts_external_reference_language || 'auto')}</select>`)}</details>`,
    '采用',
    async () => {
      const sentence = batch && !external ? lines.find((s) => s.id === $('#referenceSentence').value) : null;
      if (!sentence && !external) throw new Error(t('先选一个音频'));
      const extra = { text: $('#referenceText').value, language: $('#referenceLanguage').value };
      const latest = await api('projects/get', { project: manifest });
      if (external && batch && $('#referenceApplyQueue').checked) await api('batch/reference', { external: external.path, ...extra });
      const result = await api('projects/reference', {
        project: manifest,
        revision: latest.revision,
        ...(sentence
          ? { sentence: sentence.id, text: sentence.source_text, start: sentence.start_seconds, end: sentence.end_seconds }
          : { external: external.path, ...extra }),
      });
      if (state.project?.manifest === manifest) {
        state.project = result.project;
        window.dispatchEvent(new Event('project-changed'));
      }
      if (batch) window.dispatchEvent(new Event('batch-reference-changed'));
    },
  );
  const player = $('#referencePreview');
  let turn = 0;
  const preview = async () => {
    const mine = ++turn;
    const active = () => mine === turn && player.isConnected && $('#dialog').classList.contains('on');
    const url = external ? external.url : batch ? await previewReference(project, $('#referenceSentence').value, active) : '';
    if (url && active()) player.src = url;
  };
  if (batch)
    $('#referenceSentence').onchange = guard(async () => {
      external = null;
      $('#referenceFileName').textContent = '';
      await preview();
    });
  $('#pickReference').onclick = guard(async () => {
    const file = await chooseFile('audio/*');
    if (!file) return;
    external = await upload(file);
    $('#referenceText').value = '';
    $('#referenceFileName').textContent = file.name;
    await preview();
  });
  await preview();
}

export async function reviewDialog() {
  const overview = await api('review/get', { project: state.project.manifest });
  const actions = [
    ['accept_review', '采用候选'],
    ['keep_review', '保留主稿'],
    ['undo_review', '撤销上一次'],
    ['unlock_review', '允许重新识别'],
    ['retry_review', '重新复核'],
    ['align_review', '重新对齐时间'],
  ];
  dialog(
    '多模型复核（实验）',
    `<p class="stat">${esc(t(overview.status))}</p><div id="reviewChoices"${overview.choices.length ? '' : ' hidden'}>` +
      field('片段', `<select id="reviewWindow">${options(overview.choices, overview.choices[0]?.[1])}</select>`) +
      field('候选', '<select id="reviewCandidate"></select>') +
      `<div id="reviewDiff" class="stat"></div><audio controls id="reviewAudio" preload="none"></audio></div><div class="review-actions">${actions
        .filter(([kind]) => overview.choices.length || kind === 'retry_review')
        .map(([kind, label]) => `<button type="button" class="btn" data-review-task="${kind}">${t(label)}</button>`)
        .join('')}</div>`,
    '',
    null,
    '',
    { wide: overview.choices.length > 0 },
  );
  async function details() {
    if (!$('#reviewWindow').value) return;
    const candidate = $('#reviewCandidate').value;
    const result = await api('review/get', { project: state.project.manifest, window: $('#reviewWindow').value, candidate });
    $('#reviewCandidate').innerHTML = options(result.candidates, candidate);
    $('#reviewDiff').innerHTML = result.diff;
    localize($('#reviewDiff'));
    $('#reviewAudio').src = result.audio;
  }
  $('#reviewWindow').onchange = guard(async () => {
    $('#reviewCandidate').innerHTML = '';
    await details();
  });
  $('#reviewCandidate').onchange = guard(details);
  await details();
}

export function openProjectDialog(onOpen) {
  dialog(
    '打开已有作品',
    field('文件夹', `<span class="control"><input type="text" id="existingManifest"><button type="button" class="btn" id="browseProjectFolder">${t('选择')}</button></span>`),
    '打开',
    async () => onOpen($('#existingManifest').value.trim()),
  );
  $('#browseProjectFolder').onclick = guard(async () => {
    const picked = await api('files/folder');
    if (picked.path) $('#existingManifest').value = picked.path;
  });
}
