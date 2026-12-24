import { state, api } from './session.js';

// Where each finished dub really plays, by sentence id. The plan of the whole recording comes
// with the first answer; the sound of the dubs (waveform, volume) is fetched minute by minute.
const BLOCK = 60;
let key = '', blocks = new Map();

const keyOf = (project) => `${project.manifest}:${project.revision}`;
export const timingOf = (id) => state.timing?.dubs.get(id) || null;

// A full dub keeps its own timing settings.
export const offsetKey = (settings) =>
  settings.export_audio && settings.separation_mix_mode === 'replace' ? 'replacement_dubbing_offset_ms' : 'chinese_dubbing_offset_ms';

async function load(project, block) {
  const wanted = key;
  let result;
  try {
    result = await api('projects/timeline', { project: project.manifest, start: block * BLOCK, end: (block + 1) * BLOCK });
  } catch {
    if (wanted === key) blocks.delete(block);
    return;
  }
  if (wanted !== key || state.project !== project) return;
  const before = state.timing?.dubs || new Map();
  const same = state.timing?.key === wanted;
  const dubs = same ? before : new Map();
  for (const dub of result.dubs) {
    const { peaks, gain, skip } = before.get(dub.id) || {};
    dubs.set(dub.id, { peaks, gain, skip, ...dub });
  }
  state.timing = { key: wanted, offset: result.offset, dubs };
  window.dispatchEvent(new Event('timing-changed'));
}

export function ensureTiming(start = 0, end = 0) {
  const { project } = state;
  if (!project?.sentences.some((s) => s.tts_file)) {
    state.timing = null;
    return Promise.resolve();
  }
  if (key !== keyOf(project)) {
    key = keyOf(project);
    blocks = new Map();
  }
  const first = Math.floor(Math.max(0, start) / BLOCK);
  for (let block = first; block <= Math.floor(Math.max(start, end) / BLOCK); block += 1)
    if (!blocks.has(block)) blocks.set(block, load(project, block));
  return Promise.all(blocks.values());
}

export function clearTiming() {
  key = '';
  blocks = new Map();
  state.timing = null;
}
