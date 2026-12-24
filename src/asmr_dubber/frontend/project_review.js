import { state, api, esc, t, icon, flushSaves, startTask, guard, projectBusy, projectTask } from './session.js';

// Lines that never get a dub: sound effects, fillers, recognition noise.
const SILENT = ['skipped_sound', 'skipped_filler', 'skipped_hallucination', 'skipped_tts'];
export const isSilent = (sentence) => SILENT.includes(sentence.status);
export const textOf = (sentence) => sentence.target_text ?? sentence.zh_text ?? '';

// Residual-voice flag from the last replacement mix (an energy estimate, see replacement-report.json).
export const residualFlag = (sentence) => state.project?.replacement_report?.[sentence.id] || null;
export const dubWarning = (sentence) => (sentence.tts_file && sentence.tts_warning) || '';
export const needsCheck = (sentence) =>
  Boolean(
    sentence.enabled &&
      (sentence.translation_warning || sentence.error || dubWarning(sentence) || residualFlag(sentence)),
  );

const tooLong = (sentence) => (sentence.translation_warning || '').includes('超出时长预算');
function lengthText(sentence) {
  const [, used, budget] = /译文 (\d+) 超出时长预算 (\d+)/.exec(sentence.translation_warning || '') || [];
  if (!budget) return '';
  return state.project.settings.tts_target_language === 'en'
    ? t('译文 {used} 个音节，这段时间约能说 {budget} 个', { used, budget })
    : t('译文 {used} 字，这段时间约能说 {budget} 字', { used, budget });
}
const DUB_PROBLEMS = [
  ['回听', '可能读错'], ['几乎没有声音', '没有声音'], ['短太多', '可能漏字'], ['长太多', '可能多字'], ['削波', '有爆音'],
];

function working(sentence) {
  const task = projectTask();
  if (!task?.request.sentence_ids?.includes(sentence.id)) return '';
  return task.kind === 'translate' ? '翻译中' : task.kind === 'synthesize' ? '配音中' : '';
}

// The few words at the end of a row: [text, tone, full explanation].
export function stateOf(sentence) {
  const busy = working(sentence);
  if (busy) return [t(busy), 'muted'];
  if (isSilent(sentence)) return ['', ''];
  if (!sentence.enabled) return [t('不处理'), 'faint'];
  if (sentence.status === 'translation_failed') return [t('翻译失败'), 'bad', sentence.error];
  if (sentence.error) return [t('配音失败'), 'bad', sentence.error];
  if (sentence.translation_warning)
    return [t(tooLong(sentence) ? '译文偏长' : '译文待检查'), 'warn', sentence.translation_warning];
  const warning = dubWarning(sentence);
  if (warning) return [t(DUB_PROBLEMS.find(([part]) => warning.includes(part))?.[1] || '配音待检查'), 'warn', warning];
  if (residualFlag(sentence)) return [t('疑似残留原声'), 'warn'];
  if (sentence.script_review_note) return [t('台本待核对'), 'warn', sentence.script_review_note];
  if (!sentence.tts_url) return ['', ''];
  const timing = state.timing?.dubs.get(sentence.id);
  if (timing?.overlap >= 0.1) return [t('重叠 {seconds} 秒', { seconds: timing.overlap.toFixed(1) }), 'warn'];
  if (timing?.speed >= 1.05) return [t('加速 {speed} 倍', { speed: timing.speed.toFixed(1) }), timing.speed >= 1.3 ? 'warn' : 'muted'];
  if (timing?.delay >= 0.1) return [t('顺延 {seconds} 秒', { seconds: timing.delay.toFixed(1) }), 'muted'];
  return [`${Number(sentence.tts_duration_seconds || 0).toFixed(1)} ${t('秒')}`, 'faint'];
}

export function statusCell(sentence) {
  const [text, tone, reason] = stateOf(sentence);
  if (!text) return '';
  const label = `<span class="${tone}"${reason ? ` title="${esc(t(reason))}"` : ''}>${esc(text)}</span>`;
  return ['warn', 'bad'].includes(tone) ? `<button type="button" class="link" data-show-sentence>${label}</button>` : label;
}

function residualText(flag) {
  return flag.reasons
    .map((reason) => {
      if (reason === 'residual_voice') return t('替换后残留的声音偏大（{db} dB）', { db: Number(flag.residual_db).toFixed(1) });
      if (reason === 'residual_speech')
        return flag.recognized_residual ? t('检测到残留原声语音：{text}', { text: flag.recognized_residual }) : t('检测到残留原声语音');
      return t('这句前后约 {seconds} 秒的人声没有被任何句子覆盖', {
        seconds: Math.max(flag.uncovered_before_seconds, flag.uncovered_after_seconds).toFixed(1),
      });
    })
    .join('；');
}

// Every open question about a sentence with what can be done about it, for the side panel.
export function problemsHTML(sentence) {
  if (!sentence.enabled) return '';
  const id = esc(sentence.id);
  const off = projectBusy() ? ' disabled' : '';
  const button = (action, label) => `<button type="button" class="btn small" data-${action}="${id}"${off}>${t(label)}</button>`;
  const box = (text, ...buttons) => `<div class="problem">${esc(text)}${buttons.length ? `<div class="pair">${buttons.join('')}</div>` : ''}</div>`;
  const parts = [];
  if (sentence.error)
    parts.push(box(t(sentence.error), button(sentence.status === 'translation_failed' || !textOf(sentence) ? 'retranslate' : 'regenerate', '重试')));
  if (sentence.translation_warning)
    parts.push(box(lengthText(sentence) || t(sentence.translation_warning), ...(tooLong(sentence) ? [button('compress', '缩短译文')] : []), button('retranslate', '重新翻译')));
  if (dubWarning(sentence)) parts.push(box(t(dubWarning(sentence)), button('regenerate', '重新配音')));
  const flag = residualFlag(sentence);
  if (flag) parts.push(box(`${t('疑似残留原声')}：${residualText(flag)}`, button('keep-original', '这句保留原声')));
  if (sentence.script_review_note) parts.push(box(t(sentence.script_review_note)));
  return parts.join('');
}

// The kept versions of one dub, to compare by ear.
export function takesHTML(sentence) {
  const kept = Array.isArray(sentence.tts_candidates) ? sentence.tts_candidates : [];
  const only = sentence.tts_url && { url: sentence.tts_url, duration: sentence.tts_duration_seconds };
  const takes = kept.length || !only ? kept : [only];
  const off = projectBusy() ? ' disabled' : '';
  const rows = takes.map((take, index) => {
    const active = Number(take.attempt) === Number(sentence.tts_attempt);
    const seconds = take.duration != null ? `${Number(take.duration).toFixed(1)} ${t('秒')}` : '';
    const name = kept.length ? t('第 {n} 版', { n: index + 1 }) : '';
    const play = take.url
      ? `<button type="button" class="btn quiet icon" data-play-url="${esc(take.url)}" aria-label="${t('试听配音')} ${esc(name)}">${icon('play')}</button>`
      : '';
    const action = !kept.length ? '' : active
      ? `<span class="faint">${t('使用中')}</span>`
      : `<button type="button" class="btn quiet small" data-take="${esc(sentence.id)}" data-attempt="${esc(String(take.attempt))}"${off}>${t('用这版')}</button>`;
    return `<div class="dub-take">${play}<span class="grow">${esc(name)} <span class="faint num">${esc(seconds)}</span></span>${
      take.warning ? `<span class="warn" title="${esc(t(take.warning))}">${t('待检查')}</span>` : ''
    }${action}</div>`;
  });
  const more = sentence.enabled && textOf(sentence).trim();
  return `<div class="takes">${rows.join('')}${more ? `<button type="button" class="btn small" data-candidates="${esc(sentence.id)}"${off}>${t('再配三版')}</button>` : ''}</div>`;
}

export function initializeReview({ save, render }) {
  const find = (id) => state.project.sentences.find((s) => s.id === id);
  const actions = {
    keepOriginal: async (id) => {
      find(id).original_audio_enabled = true;
      await save(id);
      await flushSaves();
      state.project = await api('projects/get', { project: state.project.manifest });
      render();
    },
    retranslate: async (id) => startTask('translate', { sentence_ids: [id] }),
    compress: async (id) => startTask('translate', { sentence_ids: [id], compress: true }),
    // The ordinary dubbing task, limited to this sentence and forced to make a new take.
    regenerate: async (id) => {
      const sentence = find(id);
      await startTask('synthesize', { sentence_ids: [sentence.id], force: true });
    },
    candidates: async (id) => startTask('synthesize', { sentence_ids: [id], candidates: 3 }),
    take: async (id, { attempt }) => {
      await flushSaves();
      state.project = await api('projects/take', {
        project: state.project.manifest,
        revision: state.project.revision,
        sentence: id,
        attempt: Number(attempt),
      });
      render();
    },
  };
  document.addEventListener(
    'click',
    guard(async (event) => {
      const button = event.target.closest('[data-keep-original],[data-retranslate],[data-compress],[data-regenerate],[data-candidates],[data-take]');
      if (!button) return;
      if (projectBusy()) throw new Error(t('请等当前任务结束后再操作。'));
      const name = Object.keys(actions).find((key) => key in button.dataset);
      await actions[name](button.dataset[name], button.dataset);
      render();
    }),
  );
}
