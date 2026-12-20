// Session-only stage blocking. Never persist positions or replay one-shot actions.
const CUES = Object.freeze({
  idle: 0, walk: 2800, run: 2000, turn: 1800, introduce: 2700, point: 2100,
  bow: 2200, expect: 2600, surprise: 1800, nervous: 2800, celebrate: 2600,
  jump: 1500, curtain: 3800, salute: 2833, bounce: 2750, host: 2333, wave: 2333, heart: 2792
});

function home(version = 0, renderer = "auto", appearance) {
  return { version, renderer, mode: "smart", x: null, yaw: null, follow: false,
    ...(renderer === "2d" && appearance === "painted" && { appearance }) };
}
const inRange = (n, lo, hi) => Number.isFinite(n) && n >= lo && n <= hi;

function direct(previous, command) {
  const version = previous.version + 1;
  const staging = { ...previous, version };
  const { kind, value } = command;
  switch (kind) {
    case "home":
      return { staging: { ...home(version, previous.renderer, previous.appearance), yaw: 0 }, reset: true };
    case "appearance":
      if (value !== "painted") return;
      return { staging: home(version, "2d", value), reset: true, retry: true };
    case "renderer":
      if (value !== "2d" && value !== "3d") return;
      return { staging: home(version, value), reset: true, retry: value === "3d" };
    case "mode":
      if (!["free", "smart"].includes(value)) return;
      staging.mode = value;
      break;
    case "x":
      if (value !== null && !inRange(value, 0, 1)) return;
      staging.x = value;
      staging.follow = false;
      break;
    case "follow":
      if (typeof value !== "boolean") return;
      staging.follow = value;
      staging.x = null;
      break;
    case "yaw":
      if (value !== null && !inRange(value, -180, 180)) return;
      staging.yaw = value;
      break;
    case "cue":
      if (typeof value !== "string" || !Object.hasOwn(CUES, value)) return;
      return { staging, cue: { action: value, durationMs: CUES[value] } };
    default: return;
  }
  return { staging };
}

module.exports = { home, direct };
