"""What the pages do with a work, checked without a browser."""

from __future__ import annotations

from frontend_node import FRONTEND, run_in_node


def test_every_module_finds_what_it_imports(tmp_path):
    names = sorted(path.name for path in FRONTEND.glob("*.js") if path.name != "app.js")
    run_in_node(tmp_path, f"for (const name of {names}) await load(name);")


def test_merging_and_splitting_lines(tmp_path):
    run_in_node(
        tmp_path,
        """
const ops = await load('sentence_ops.js');
state.project = { source_language: 'ja', settings: { tts_target_language: 'zh' } };
const merged = ops.mergeSentences([line(1, { tts_file: 'a.wav' }), line(2)], state.project);
same([merged.id, merged.start_seconds, merged.end_seconds], ['s000001', 2, 5.5]);
same([merged.source_text, merged.zh_text], ['テスト1テスト2', '测试1测试2']);
same(merged.target_text, merged.zh_text);
same([merged.tts_file, merged.tts_candidates], [null, []]);
state.project.settings.tts_target_language = 'en';
const english = (text, i) => line(i + 1, { target_text: text, zh_text: text });
const words = ['Good', 'night.'].map(english);
same(ops.mergeSentences(words, state.project).target_text, 'Good night.');

// The text is cut after punctuation close to the wanted place, else exactly there.
same(ops.splitText('来，坐到这边来。还有热茶。', 0.6), ['来，坐到这边来。', '还有热茶。']);
same(ops.splitText('没有标点的一句', 0.5), ['没有标点', '的一句']);
same(ops.splitText('abcdef', 0.9, 2), ['ab', 'cdef']);

const long = line(1, {
  start_seconds: 10, end_seconds: 14, tts_file: 'a.wav',
  source_text: '一二三四。五六七八。', target_text: '甲乙丙丁。戊己庚辛。',
});
const heard = ops.splitSentence(long, { at: 12 });
const shape = (s) => [s.start_seconds, s.end_seconds, s.source_text, s.target_text, s.tts_file];
same(heard.map(shape), [
  [10, 12, '一二三四。', '甲乙丙丁。', null], [12, 14, '五六七八。', '戊己庚辛。', null],
]);
check(heard[0].id === long.id && heard[1].id !== long.id, 'the second half is a new line');
const typed = ops.splitSentence(long, { at: 99, cursor: { field: 'zh_text', offset: 2 } });
same([typed[0].target_text, typed[0].end_seconds], ['甲乙', 10.8]);
let refused = false;
const short = line(1, { start_seconds: 0, end_seconds: 0.3 });
try { ops.splitSentence(short); } catch { refused = true; }
check(refused, 'a very short line cannot be split');
""",
    )


def test_the_main_button_offers_the_next_unfinished_step(tmp_path):
    run_in_node(
        tmp_path,
        """
const { countsOf, nextStep } = await load('project_steps.js');
const settings = { export_audio: true };
const next = (sentences, step = 1, changes = {}) => {
  const project = { sentences, settings: { ...settings, ...changes } };
  return nextStep(project, countsOf(project), step).kind;
};
const untranslated = { target_text: '', zh_text: '' };
same(next([]), 'analyze');
same(next([line(1, untranslated)]), 'translate');
same(next([line(1), line(2, untranslated)], 3), 'translate');
same(next([line(1)]), 'synthesize');
same(next([line(1)], 1, { export_audio: false }), 'export');
same(next([line(1, { tts_file: 'a.wav' })]), 'export');
// The export page always offers the export; it asks about lines without a dub itself.
same(next([line(1)], 4), 'export');
// Sound effects and disabled lines are nobody's work.
const idle = [
  line(2, { status: 'skipped_sound', ...untranslated }),
  line(3, { enabled: false, ...untranslated }),
];
const done = line(1, { tts_file: 'a.wav' });
same(next([done, ...idle]), 'export');
const sentences = [done, line(4, { chinese_audio_enabled: false }), ...idle];
const { lines, translated, toDub, dubbed, dubbable } = countsOf({ sentences });
same([lines, translated, toDub, dubbed, dubbable], [2, 2, 1, 1, 0]);
""",
    )


def test_row_states_name_the_problem(tmp_path):
    run_in_node(
        tmp_path,
        """
const { stateOf, problemsHTML, needsCheck } = await load('project_review.js');
state.project = { settings: { tts_target_language: 'zh' }, replacement_report: {} };
state.timing = null;
const dubbed = { tts_file: 'a.wav', tts_url: '/a', tts_duration_seconds: 1.74 };
const text = (extra) => stateOf(line(1, extra))[0];
same(text({}), '');
same(text(dubbed), '1.7 秒');
same(text({ status: 'skipped_sound' }), '');
same(text({ enabled: false }), '不处理');
same(text({ status: 'translation_failed', error: '服务返回了空内容' }), '翻译失败');
same(text({ error: '显存不足' }), '配音失败');
same(text({ ...dubbed, tts_warning: '配音只有 0.3 秒，比文字短太多，可能漏字' }), '可能漏字');
state.timing = { dubs: new Map([['s000001', { speed: 1.2, delay: 0, overlap: 0 }]]) };
same(text(dubbed), '加速 1.2 倍');
const warning = '译文 15 超出时长预算 11 的 20% 以上，配音可能赶不上。';
const long = line(1, { translation_warning: warning });
same(stateOf(long)[0], '译文偏长');
check(needsCheck(long) && !needsCheck(line(2)), 'only the long line has to be checked');
const html = problemsHTML(long);
check(html.includes('译文 15 字，这段时间约能说 11 字'), html);
check(html.includes('data-compress="s000001"'), html);
same(problemsHTML({ ...long, enabled: false }), '');
""",
    )


def test_times_can_be_typed_in_the_usual_ways(tmp_path):
    run_in_node(
        tmp_path,
        """
const { parseTime } = await load('sentence_panel.js');
same(['12:09.5', '1:02:03', '7.25', ' 0：08 '].map(parseTime), [729.5, 3723, 7.25, 8]);
for (const wrong of ['', 'abc', '1:2:3:4', '-3']) {
  let refused = false;
  try { refused = parseTime(wrong) === undefined; } catch { refused = true; }
  check(refused, `accepted ${wrong}`);
}
""",
    )


def test_undo_hands_a_dropped_dub_back_to_the_server(tmp_path):
    run_in_node(
        tmp_path,
        """
const editor = await load('sentence_editor.js');
const dub = { tts_file: 'dub/s000001_1.wav', tts_cache_key: 'key', tts_attempt: 1 };
state.project = { sentences: [line(1, dub), line(2)], source: { duration_seconds: 20 } };
state.picked = new Set();
const saved = [];
editor.initializeSentenceEditor({
  filteredSentences: () => state.project.sentences,
  renderProject() {}, refreshSentence() {}, syncBusy() {}, deleteSelection() {},
  saveRows: async (only, dubs = []) => { saved.push([only, dubs.map((d) => d.tts_file)]); },
});
const [first] = state.project.sentences;
await editor.commitSentenceEdit(first, { zh_text: '测试1' }, { zh_text: '改过' });
same([first.target_text, first.tts_file], ['改过', null]);
await editor.undoEdit();
same(first.target_text, '测试1');
same(saved, [['s000001', []], ['s000001', ['dub/s000001_1.wav']]]);
""",
    )


def test_an_export_with_undubbed_lines_asks_first(tmp_path):
    run_in_node(
        tmp_path,
        """
const { runStep } = await load('project_steps.js');
const sent = [];
globalThis.fetch = async (url, { body }) => {
  sent.push(JSON.parse(body));
  const task = { id: 't', status: 'queued', request: {} };
  return { ok: true, status: 200, headers: { get: () => '' }, json: async () => task };
};
state.project = {
  manifest: 'project.json', revision: 3, settings: { export_audio: true, export_subtitles: 'zh' },
  sentences: [line(1, { tts_file: 'a.wav' })],
};
await runStep('export');
same([sent.length, sent[0].kind, 'allow_missing' in sent[0]], [1, 'export', false]);
state.project.sentences.push(line(2));
await runStep('export');
same([sent.length, el('#dialogTitle').textContent], [1, '还有 1 句没有配音']);
await el('#dialogOther').onclick();
same([sent[1].kind, sent[1].allow_missing, sent[1].language], ['export', true, 'zh']);
await el('#dialogSubmit').onclick();
same([sent[2].kind, sent[2].until], ['auto', 'export']);
""",
    )
