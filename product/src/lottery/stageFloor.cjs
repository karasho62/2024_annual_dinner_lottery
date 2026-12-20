// Horizontal foot-plane planner in CSS pixels. A fixed depth keeps apparent
// height stable between a shop scene, a single winner and a full page of names.
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const inFrame = value => Number.isFinite(value) && value >= 0 && value <= 1;
function parseBounds(message) {
  const { feet, box, moveX, tracking3d } = message || {};
  if (!Array.isArray(feet) || feet.length !== 2 || !inFrame(feet[0]) || !inFrame(feet[1]) ||
      !Array.isArray(box) || box.length !== 4 || !box.every(inFrame) ||
      !(box[0] < box[2] && box[1] < box[3])) return null;
  return {
    feet: [...feet], box: [...box],
    moveX: Number.isFinite(moveX) ? clamp(moveX, -1, 1) : null,
    tracking3d: ["tracked", "inferred", "lost"].includes(tracking3d) ? tracking3d : "manual"
  };
}

function geometry(width, height, { box, feet }) {
  const w = Math.min(.188 * width, .36 * height);
  const h = w * 4 / 3;
  // Dynamic camera framing lets an outstretched hand lean into free space.
  // Anchor the horizontal crop rather than counter-panning the whole iframe.
  const x = w / 2, y = feet[1] * h, footOffset = feet[0] * w - x;
  // The current skinned pose includes the hat, props and hands. Its union with
  // the crop guards frames between reports, including a sudden prop swap.
  const pose = [box[0] * w - x, box[1] * h - y, box[2] * w - x, box[3] * h - y];
  const swept = [Math.min(-x, pose[0]), Math.min(-y, pose[1]),
    Math.max(w - x, pose[2]), Math.max(h - y, pose[3])];
  // Retain the entire lower fringe across hot changes of the renderer. A
  // paused or falling-back Studio may conservatively report the whole frame.
  const floor = Math.min(.94 * height, .965 * height - swept[3]);
  const gap = Math.max(4, width * .006);
  return { w, h, x, y, footOffset, pose, swept, floor, gap };
}

// Subtract forbidden foot positions. Whole connected intervals matter: picking
// only a safe destination could otherwise walk directly through an award list.
function lanes(width, height, body, boxes) {
  const { floor, swept, gap } = body;
  const [left, top, right] = swept;
  if (width <= 0 || height <= 0 || floor + top < gap) return [];
  let spans = [[gap - left, width - right - gap]];
  for (const rect of boxes) {
    if (!rect || rect.bottom <= rect.top || rect.right <= rect.left ||
        rect.top >= floor + Math.max(0, body.pose[3]) + gap || rect.bottom <= floor + top - gap) continue;
    const start = rect.left - right - gap, end = rect.right - left + gap;
    const split = [];
    for (const [a, b] of spans) {
      if (a <= start) split.push([a, Math.min(start, b)]);
      if (b >= end) split.push([Math.max(end, a), b]);
    }
    spans = split;
  }
  return spans.filter(([a, b]) => b >= a);
}

function plan(spans, requested, current) {
  if (!spans.length) return null;
  const occupied = current == null ? null : spans.find(([a, b]) => current >= a - .01 && current <= b + .01);
  let target = null;
  for (const [a, b] of occupied ? [occupied] : spans) {
    const x = clamp(requested, a, b);
    if (target === null || Math.abs(x - requested) < Math.abs(target - requested)) target = x;
  }
  return { target, constrained: Math.abs(requested - target) > 1, reenter: current != null && !occupied };
}

function advance(current, target, v, dt, width, speed) {
  // No catch-up jump when a background tab or a busy compositor resumes.
  const delta = target - current;
  if (Math.abs(delta) < .35) return { x: target, velocity: 0 };
  const seconds = clamp(dt, 0, 40) / 1000;
  const acceleration = width * speed * 4.5;
  const cap = Math.min(speed * width, Math.sqrt(2 * acceleration * Math.abs(delta)));
  const velocity = clamp(Math.sign(delta) * cap, v - acceleration * seconds, v + acceleration * seconds);
  const step = clamp(velocity * seconds, Math.min(0, delta), Math.max(0, delta));
  return { x: current + step, velocity: step === delta ? 0 : velocity };
}

// Trapezoidal speed envelope. On a short move the ramps meet before the
// cruise speed is reached. Studio receives one signed stride budget per trip.
function journey(delta, velocity, width, frameWidth, speed) {
  const distance = Math.abs(delta);
  const vmax = width * speed;
  const a = 4.5 * vmax;
  const v0 = clamp(Math.sign(delta) * velocity, -vmax, vmax);
  const peak = Math.min(vmax, Math.sqrt(a * distance + Math.max(0, v0) ** 2 / 2));
  const coast = Math.max(0, distance - (peak ** 2 - Math.max(0, v0) ** 2 / 2) / a);
  const seconds = (Math.max(0, peak - v0) + peak) / a + (peak > 0 ? coast / peak : 0);
  return { travelX: delta / frameWidth, durationMs: clamp(Math.round(seconds * 1000), 120, 12000) };
}

module.exports = { parseBounds, geometry, lanes, plan, advance, journey };
