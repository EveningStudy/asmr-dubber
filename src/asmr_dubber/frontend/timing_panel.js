import { $, state, api, t, clock, guard, projectBusy } from './session.js';
import { timingOf, ensureTiming, offsetKey } from './dub_timing.js';
import { position, isPlaying, seek, playSentence } from './player.js';
import { fitCanvas, drawWave, color } from './wave.js';

// Two lanes over the same time: the recorded lines, whose edges can be dragged, and the dubs,
// whose places follow from them.
const LEFT = 64, RULER = 24, LANE = 64, GAP = 8, EDGE = 7, SHORTEST = 0.08;
const view = { start: 0, span: 16 };
const chunks = new Map();
let shown = false, drag = null, hooks = null, drawing = false;

const canvas = () => $('#timingCanvas');
const total = () => state.project.source.duration_seconds;
const selected = () => state.project?.sentences.find((s) => s.id === state.selected);
const laneWidth = () => Math.max(1, canvas().clientWidth - LEFT);
const xOf = (seconds) => LEFT + ((seconds - view.start) / view.span) * laneWidth();
const timeAt = (x) => view.start + ((x - LEFT) / laneWidth()) * view.span;
export const timingShown = () => shown;

function moveView(start, span = view.span) {
  view.span = Math.max(3, Math.min(120, total(), span));
  view.start = Math.max(0, Math.min(total() - view.span, start));
}

// The recording in blocks of 512 steps; blocks of one size share a grid and stay cached.
function sourceChunks() {
  const length = 2 ** (Math.ceil(Math.log2(view.span)) - 1);
  const found = [];
  for (let index = Math.floor(view.start / length); index * length < view.start + view.span; index += 1) {
    const key = `${state.project.manifest}:${length}:${index}`;
    if (!chunks.has(key)) {
      if (chunks.size > 60) chunks.delete(chunks.keys().next().value);
      chunks.set(key, null);
      const start = index * length;
      const end = Math.min(total(), start + length);
      if (start >= end) continue;
      api('projects/waveform', { project: state.project.manifest, start, end, bins: 512, absolute: true })
        .then((result) => {
          chunks.set(key, result);
          draw();
        })
        .catch(() => chunks.delete(key));
    }
    if (chunks.get(key)) found.push(chunks.get(key));
  }
  return found;
}

function drawRuler(context, width) {
  const step = [0.5, 1, 2, 5, 10, 20, 30].find((size) => (size / view.span) * laneWidth() > 90) || 60;
  context.fillStyle = color('t3');
  context.textAlign = 'center';
  for (let at = Math.ceil(view.start / step) * step; at < view.start + view.span; at += step) {
    const x = xOf(at);
    if (x > LEFT + 14 && x < width - 14) context.fillText(step < 1 && at % 1 ? `${clock(at)}.5` : clock(at), x, 15);
  }
}

function drawBlock(context, { from, to, top, text, fill }) {
  const x = xOf(from);
  const width = Math.max(3, xOf(to) - x);
  context.fillStyle = fill;
  context.beginPath();
  context.roundRect(x, top, width, LANE, 5);
  context.fill();
  if (width < 26) return;
  context.save();
  context.beginPath();
  context.rect(x, top, width - 6, LANE);
  context.clip();
  context.fillStyle = color('t');
  context.textAlign = 'left';
  context.fillText(text, x + 8, top + 16);
  context.restore();
}

function render() {
  drawing = false;
  const area = shown && state.project ? fitCanvas(canvas()) : null;
  if (!area) return;
  const { context, width } = area;
  const dubTop = RULER + LANE + GAP;
  const lines = state.project.sentences.filter((s) => s.end_seconds > view.start && s.start_seconds < view.start + view.span);
  const dubs = state.project.sentences
    .map((sentence) => ({ sentence, dub: timingOf(sentence.id) }))
    .filter(({ dub }) => dub && dub.start < view.start + view.span && dub.start + dub.duration > view.start);
  context.font = `12px ${getComputedStyle(document.body).fontFamily}`;
  drawRuler(context, width);
  context.textAlign = 'left';
  context.fillStyle = color('t2');
  context.fillText(t('原声'), 14, RULER + LANE / 2 + 4);
  context.fillText(t('配音'), 14, dubTop + LANE / 2 + 4);
  context.save();
  context.beginPath();
  context.rect(LEFT, 0, width - LEFT, RULER + LANE * 2 + GAP);
  context.clip();
  for (const s of lines)
    drawBlock(context, {
      from: s.start_seconds, to: s.end_seconds, top: RULER, text: s.source_text,
      fill: color(s.id === state.selected ? 'as' : 'soft'),
    });
  const parts = sourceChunks();
  const loudest = Math.max(0.01, ...parts.flatMap((part) => part.peaks));
  for (const part of parts)
    drawWave(context, part.peaks, {
      x: xOf(part.start), width: xOf(part.end) - xOf(part.start), middle: RULER + 41, height: 42, fill: color('w2'), top: loudest,
    });
  for (const { sentence, dub } of dubs) {
    const end = dub.start + dub.duration;
    drawBlock(context, { from: dub.start, to: end, top: dubTop, text: sentence.target_text || '', fill: color('as') });
    drawWave(context, dub.peaks, {
      x: xOf(dub.start), width: xOf(end) - xOf(dub.start), middle: dubTop + 41, height: 36,
      fill: color('a'),
    });
  }
  const active = selected();
  if (active) {
    context.fillStyle = color('a');
    for (const at of [active.start_seconds, active.end_seconds]) context.fillRect(xOf(at) - 1.5, RULER, 3, LANE);
  }
  context.fillStyle = color('t');
  context.fillRect(xOf(position()) - 0.75, RULER - 4, 1.5, LANE * 2 + GAP + 8);
  context.restore();
}

function draw() {
  if (drawing || !shown) return;
  drawing = true;
  requestAnimationFrame(render);
}

function showOffset() {
  const seconds = Number(state.project.settings[offsetKey(state.project.settings)] || 0) / 1000;
  $('#dubOffset').textContent = `${seconds.toFixed(1)} ${t('秒')}`;
}

// After an edit, another selection or new timing: keep the selected line in view.
export function refreshWaveform({ follow = false } = {}) {
  if (!shown || !state.project) return;
  const sentence = selected();
  if (follow && sentence && (sentence.start_seconds < view.start || sentence.end_seconds > view.start + view.span))
    moveView(sentence.start_seconds - view.span * 0.35);
  showOffset();
  const busy = projectBusy();
  for (const id of ['#setStart', '#setEnd']) $(id).disabled = busy || !sentence;
  for (const id of ['#offsetMinus', '#offsetPlus']) $(id).disabled = busy;
  ensureTiming(view.start, view.start + view.span);
  draw();
}

export function clearWaveformCache() {
  chunks.clear();
  moveViewToStart();
}
function moveViewToStart() {
  view.start = 0;
  view.span = 16;
}

export function toggleTiming(open = !shown) {
  shown = open;
  $('#timing').hidden = !open;
  $('#timingToggle').setAttribute('aria-pressed', String(open));
  if (open) {
    const sentence = selected();
    if (sentence) moveView(sentence.start_seconds - view.span * 0.35);
    refreshWaveform();
  }
  window.dispatchEvent(new Event('timing-toggled'));
}

async function moveEdge(side, seconds) {
  const sentence = selected();
  if (!sentence) return;
  const value = Number(seconds.toFixed(2));
  const [start, end] = side === 'start' ? [value, sentence.end_seconds] : [sentence.start_seconds, value];
  if (end - start < SHORTEST) throw new Error(t('结束要晚于开始'));
  await hooks.commitTimes(sentence, start, end);
}

const edgeAt = (x) => {
  const sentence = selected();
  if (!sentence || projectBusy()) return null;
  const [start, end] = [xOf(sentence.start_seconds), xOf(sentence.end_seconds)];
  // On a very short line the nearer edge wins, so both stay reachable.
  const near = Math.abs(x - start) <= Math.abs(x - end) ? ['start', start] : ['end', end];
  return Math.abs(x - near[1]) <= EDGE ? near[0] : null;
};

function lineAt(x, y) {
  const at = timeAt(x);
  if (y > RULER + LANE + GAP / 2)
    return state.project.sentences.find((s) => {
      const dub = timingOf(s.id);
      return dub && dub.start <= at && dub.start + dub.duration >= at;
    });
  return state.project.sentences.find((s) => s.start_seconds <= at && s.end_seconds >= at);
}

function onDown(event) {
  const x = event.offsetX;
  const side = event.offsetY > RULER && event.offsetY < RULER + LANE ? edgeAt(x) : null;
  const sentence = selected();
  drag = side
    ? { side, sentence, start: sentence.start_seconds, end: sentence.end_seconds }
    : { x, y: event.offsetY, from: view.start, moved: false };
  canvas().setPointerCapture(event.pointerId);
}

function onMove(event) {
  const x = event.offsetX;
  if (!drag) {
    const onEdge = event.offsetY > RULER && event.offsetY < RULER + LANE && edgeAt(x);
    canvas().style.cursor = onEdge ? 'ew-resize' : 'default';
    return;
  }
  if (!drag.side) {
    if (Math.abs(x - drag.x) > 4) drag.moved = true;
    if (drag.moved) moveView(drag.from - ((x - drag.x) / laneWidth()) * view.span);
  } else {
    const { sentence } = drag;
    const at = Number(Math.max(0, Math.min(total(), timeAt(x))).toFixed(2));
    if (drag.side === 'start') sentence.start_seconds = Math.min(at, sentence.end_seconds - SHORTEST);
    else sentence.end_seconds = Math.max(at, sentence.start_seconds + SHORTEST);
    window.dispatchEvent(new Event('sentence-dragged'));
  }
  draw();
}

const onUp = guard(async (event) => {
  if (!drag) return;
  const done = drag;
  drag = null;
  if (done.side) {
    const { sentence } = done;
    const [start, end] = [sentence.start_seconds, sentence.end_seconds];
    sentence.start_seconds = done.start;
    sentence.end_seconds = done.end;
    if (start !== done.start || end !== done.end) await hooks.commitTimes(sentence, start, end);
  } else if (done.moved) {
    ensureTiming(view.start, view.start + view.span);
  } else if (event.type === 'pointerup') {
    const sentence = lineAt(done.x, done.y);
    if (sentence && sentence.id !== state.selected) hooks.select(sentence.id);
    seek(timeAt(done.x));
  }
  draw();
});

const changeOffset = (step) =>
  guard(async () => {
    const key = offsetKey(state.project.settings);
    await hooks.saveSetting({ [key]: Math.round((state.project.settings[key] || 0) / 100 + step) * 100 });
    showOffset();
  });

export function initializeWaveform(editorHooks) {
  hooks = editorHooks;
  $('#timingToggle').onclick = () => toggleTiming();
  $('#setStart').onclick = guard(() => moveEdge('start', position()));
  $('#setEnd').onclick = guard(() => moveEdge('end', position()));
  $('#offsetMinus').onclick = changeOffset(-1);
  $('#offsetPlus').onclick = changeOffset(1);
  const node = canvas();
  node.onpointerdown = onDown;
  node.onpointermove = onMove;
  node.onpointerup = onUp;
  node.onpointercancel = onUp;
  node.ondblclick = guard(() => playSentence(selected()));
  node.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      if (event.shiftKey || Math.abs(event.deltaX) > Math.abs(event.deltaY)) {
        moveView(view.start + ((event.deltaX || event.deltaY) / 1000) * view.span);
      } else {
        const at = timeAt(event.offsetX);
        const span = view.span * 1.2 ** Math.sign(event.deltaY);
        moveView(view.start, span);
        moveView(at - ((event.offsetX - LEFT) / laneWidth()) * view.span);
      }
      ensureTiming(view.start, view.start + view.span);
      draw();
    },
    { passive: false },
  );
  window.addEventListener('player-moved', () => {
    if (!shown || !state.project) return;
    const at = position();
    if (isPlaying() && !drag && (at < view.start || at > view.start + view.span * 0.95)) moveView(at - view.span * 0.1);
    draw();
  });
  for (const name of ['timing-changed', 'theme-changed', 'resize']) window.addEventListener(name, draw);
}
