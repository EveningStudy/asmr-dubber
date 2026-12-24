import { $, state, api, t, clock, esc, guard, setPlaying, registerAudioStopper, stopAllAudio } from './session.js';
import { ensureTiming, timingOf } from './dub_timing.js';
import { fitCanvas, drawWave, color } from './wave.js';

// One clock for everything: the recording, or an exported mix. Dubs are started at their place
// on that clock, so a changed line can be heard in context without exporting again.
const PRODUCTS = { bilingual: '双语版', replacement: '完全配音' };
const AHEAD = 4, DRIFT = 0.25;
let wanted = 'both', only = null, stopAt = null, looping = false, timer = null, current = '';
let mix = null, overview = { key: '', peaks: [] };
const voices = new Map();

const hasDubs = () => Boolean(state.project?.sentences.some((s) => s.tts_url));
const products = () => (state.project?.compare_tracks || []).filter((track) => PRODUCTS[track.key]);
const selected = () => state.project?.sentences.find((s) => s.id === state.selected);

export function listenMode() {
  if (only) return only;
  if (products().some((track) => track.key === wanted)) return wanted;
  return hasDubs() && ['dub', 'both'].includes(wanted) ? wanted : 'source';
}
const lead = () => (mix && PRODUCTS[listenMode()] ? mix : $('#sourcePlayer'));
export const position = () => lead()?.currentTime || 0;
export const isPlaying = () => timer !== null;

// What belongs to one sentence in the chosen mode: the original line, its dub, or both.
function rangeOf(sentence) {
  const dub = listenMode() === 'source' ? null : timingOf(sentence.id);
  if (!dub) return [sentence.start_seconds, sentence.end_seconds];
  const end = dub.start + dub.duration;
  return listenMode() === 'dub' ? [dub.start, end] : [Math.min(sentence.start_seconds, dub.start), Math.max(sentence.end_seconds, end)];
}

function silence() {
  voices.forEach((voice) => voice.pause());
  voices.clear();
}

function scheduleVoices(at) {
  if (!['dub', 'both'].includes(listenMode())) return;
  ensureTiming(at, at + AHEAD * 4);
  for (const sentence of state.project.sentences) {
    const dub = timingOf(sentence.id);
    if (!dub || !sentence.tts_url || dub.start > at + AHEAD || dub.start + dub.duration < at) continue;
    let voice = voices.get(sentence.id);
    if (!voice) {
      voice = new Audio(sentence.tts_url);
      voices.set(sentence.id, voice);
    }
    voice.volume = Math.min(1, 10 ** ((dub.gain || 0) / 20));
    voice.playbackRate = dub.speed;
    const elapsed = at - dub.start;
    if (elapsed < 0) continue;
    const inside = (dub.skip || 0) + elapsed * dub.speed;
    if (!voice.paused && Math.abs(voice.currentTime - inside) < DRIFT) continue;
    if (voice.ended || elapsed > dub.duration - 0.05) continue;
    voice.currentTime = inside;
    voice.play().catch(() => {});
  }
  for (const [id, voice] of voices) {
    const dub = timingOf(id);
    if (dub && at <= dub.start + dub.duration && at >= dub.start - AHEAD) continue;
    voice.pause();
    voices.delete(id);
  }
}

export function pause() {
  clearInterval(timer);
  timer = null;
  only = null;
  $('#sourcePlayer')?.pause?.();
  mix?.pause();
  silence();
  setPlaying(false);
  mark('');
  window.dispatchEvent(new Event('player-moved'));
}

export function seek(seconds) {
  const player = lead();
  if (!player) return;
  stopAt = null;
  silence();
  player.currentTime = Math.max(0, Math.min(seconds, state.project.source.duration_seconds));
  show();
}

function mark(id) {
  if (id === current) return;
  const before = current;
  current = id;
  state.playing = id;
  window.dispatchEvent(new CustomEvent('sentence-playing', { detail: { id, before } }));
}

function tick() {
  const player = lead();
  const at = player.currentTime;
  const loop = looping && selected() ? rangeOf(selected()) : null;
  if (loop && (at >= loop[1] || at < loop[0] - 0.1)) {
    seek(loop[0]);
    return;
  }
  if (player.ended || (stopAt !== null && at >= stopAt)) {
    stopAt = null;
    pause();
    return;
  }
  scheduleVoices(at);
  mark(state.project.sentences.findLast((s) => s.start_seconds <= at && s.end_seconds > at)?.id || '');
  show();
}

export async function play(until = null) {
  const player = lead();
  if (!state.project || !player) return;
  stopAllAudio('transport');
  if (player.ended) player.currentTime = 0;
  // The first seconds need their dubs before the clock starts.
  if (listenMode() !== 'source') await ensureTiming(player.currentTime, player.currentTime + AHEAD);
  $('#sourcePlayer').muted = listenMode() === 'dub';
  stopAt = until;
  await player.play();
  clearInterval(timer);
  timer = setInterval(tick, 40);
  setPlaying(true);
  tick();
}

// `mode` plays this one sentence differently from what is chosen in the bar.
export async function playSentence(sentence, mode = null) {
  if (!sentence) return;
  pause();
  only = mode;
  if (listenMode() !== 'source') await ensureTiming(sentence.start_seconds, sentence.end_seconds);
  const [start, end] = rangeOf(sentence);
  seek(start);
  await play(end);
}

// A finished file on its own: another take, a reference line, a voice sample.
export async function playClip(url) {
  stopAllAudio('dub');
  const player = $('#dubPlayer');
  player.src = url;
  await player.play();
}

function drawOverview(ratio) {
  const canvas = fitCanvas($('#overview'));
  if (!canvas) return;
  const { context, width, height } = canvas;
  const shape = { x: 0, width, middle: height / 2, height };
  drawWave(context, overview.peaks, { ...shape, fill: color('w') });
  context.save();
  context.beginPath();
  context.rect(0, 0, ratio * width, height);
  context.clip();
  drawWave(context, overview.peaks, { ...shape, fill: color('a') });
  context.restore();
}

let drawn = '';
function show(force = false) {
  if (!state.project) return;
  const total = state.project.source.duration_seconds;
  const at = Math.min(position(), total);
  $('#playerTime').textContent = `${clock(at)} / ${clock(total)}`;
  const { clientWidth } = $('#overview');
  const shown = `${Math.round((at / total) * clientWidth)}:${clientWidth}`;
  if (force || shown !== drawn) {
    drawn = shown;
    drawOverview(at / total);
  }
  window.dispatchEvent(new Event('player-moved'));
}

export function modesHTML() {
  const modes = [['原声', 'source'], ...(hasDubs() ? [['配音', 'dub'], ['同时', 'both']] : [])];
  const items = modes.map(([label, value]) => [t(label), value]);
  for (const track of products()) items.push([`${t(PRODUCTS[track.key])}${track.stale ? t('（旧）') : ''}`, track.key]);
  return items
    .map(([label, value]) => `<option value="${value}"${value === listenMode() ? ' selected' : ''}>${esc(label)}</option>`)
    .join('');
}

function loadMix() {
  const track = products().find((item) => item.key === listenMode());
  const url = track ? `${track.url}#${track.modified ?? ''}` : '';
  if ((mix?.dataset.track || '') === url) return;
  mix?.pause();
  mix = null;
  if (!track) return;
  mix = new Audio(track.url);
  mix.dataset.track = url;
}

export function renderPlayer(project) {
  const html = modesHTML();
  const select = $('#listenMode');
  if (select.dataset.shown !== html) select.innerHTML = html;
  select.dataset.shown = html;
  if (isPlaying() && mix && !products().some((track) => track.key === listenMode())) pause();
  loadMix();
  const player = $('#sourcePlayer');
  if (player.dataset.manifest !== project.manifest) {
    player.dataset.manifest = project.manifest;
    player.src = project.source_url;
  }
  ensureTiming();
  show(true);
  if (overview.key === project.manifest) return;
  overview = { key: project.manifest, peaks: [] };
  api('projects/waveform', { project: project.manifest, start: 0, end: project.source.duration_seconds, bins: 512 })
    .then((result) => {
      if (overview.key !== project.manifest) return;
      overview.peaks = result.peaks;
      show(true);
    })
    .catch(() => {});
}

async function switchMode(mode) {
  const at = position();
  const playing = isPlaying();
  pause();
  wanted = mode;
  $('#listenMode').dataset.shown = '';
  loadMix();
  lead().currentTime = at;
  if (playing) await play();
  else show(true);
}

export function togglePlay() {
  if (!isPlaying()) return play();
  pause();
  return undefined;
}

export function initializePlayer() {
  registerAudioStopper('transport', () => isPlaying() && pause());
  $('#playSource').onclick = guard(togglePlay);
  $('#listenMode').onchange = guard((event) => switchMode(event.target.value));
  $('#loopSentence').onclick = () => {
    looping = !looping;
    $('#loopSentence').setAttribute('aria-pressed', String(looping));
  };
  const canvas = $('#overview');
  const jump = (event) => {
    const box = canvas.getBoundingClientRect();
    seek(((event.clientX - box.left) / box.width) * state.project.source.duration_seconds);
  };
  canvas.onpointerdown = (event) => {
    canvas.setPointerCapture(event.pointerId);
    jump(event);
  };
  canvas.onpointermove = (event) => canvas.hasPointerCapture(event.pointerId) && jump(event);
  window.addEventListener('theme-changed', () => show(true));
  window.addEventListener('resize', () => show(true));
}
