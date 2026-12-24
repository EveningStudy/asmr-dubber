// Drawing shared by the overview below the table and the timing lanes.
export function fitCanvas(canvas) {
  const { clientWidth: width, clientHeight: height } = canvas;
  const context = canvas.getContext('2d');
  if (!width || !context) return null;
  const scale = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(width * scale) || canvas.height !== Math.round(height * scale)) {
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
  }
  context.setTransform(scale, 0, 0, scale, 0, 0);
  context.clearRect(0, 0, width, height);
  return { context, width, height };
}

const styles = () => getComputedStyle(document.documentElement);
export const color = (name) => styles().getPropertyValue(`--${name}`).trim();

// One closed shape, mirrored around `middle`; quiet passages stay visible.
export function drawWave(context, peaks, { x, width, middle, height, fill, top = 1 }) {
  if (!peaks?.length || width <= 0) return;
  const step = width / peaks.length;
  const level = (value) => Math.max(0.6, Math.min(1, value / top) ** 0.6 * (height / 2));
  const place = (i) => (i === 0 ? x : i === peaks.length - 1 ? x + width : x + (i + 0.5) * step);
  context.beginPath();
  context.moveTo(x, middle);
  peaks.forEach((value, i) => context.lineTo(place(i), middle - level(value)));
  for (let i = peaks.length - 1; i >= 0; i -= 1) context.lineTo(place(i), middle + level(peaks[i]));
  context.closePath();
  context.fillStyle = fill;
  context.fill();
}
