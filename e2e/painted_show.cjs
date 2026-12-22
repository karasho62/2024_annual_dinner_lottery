// Offline protocol fixture. No server, event files, recording or account.
// Pipe stdout to a local JSON file and pass it to Studio's film harness.
"use strict";
const { MOTION_PRESETS, buildPoseSelection } = require("../server/avatarBridge.js");

function paintedShow() {
  const events = [];
  let seq = 0;
  function pose(at, label, motionPreset, emotion, ids = ["arm_L", "arm_R"]) {
    const keys = motionPreset && MOTION_PRESETS[motionPreset];
    if (motionPreset && !keys) throw Error("Missing gesture " + motionPreset);
    const config = {
      seq: ++seq, mode: "manual", personality: "warm", emotion, replaceGesture: true,
      ...buildPoseSelection(ids), ...(keys && { motionPreset, keyframes: keys })
    };
    if (config.poseIntent.skipped) throw Error("Incompatible " + label);
    events.push({ at, label, config });
  }
  function line(at, durationMs, text, reading = false) {
    const cueId = "test-" + ++seq;
    const add = (timeMs, frame) => events.push({ at: at + timeMs,
      audio: { seq, cueId, timeMs, ...frame } });
    add(0, { status: "started", text, durationMs, nameReading: reading });
    // A deterministic phrase envelope. No speech is played or recorded.
    for (let t = 40; t < durationMs; t += 40) {
      const pressure = Math.max(0, Math.sin(2 * Math.PI * t / durationMs + .15));
      const level = (.37 + .23 * Math.sin(t / 51)) * (.46 + .52 * pressure);
      add(t, { status: "playing", level: Number(level.toFixed(4)) });
    }
    add(durationMs, { status: "ended" });
  }

  pose(0, "welcome", "greet_wave", "happy");
  line(2100, 1840, "各位夥伴，晚上好！");
  pose(2260, "introduction", "introduce", "happy");
  pose(4760, "listening", "listening", "neutral");
  pose(7380, "wait", undefined, "tense", ["arm_L_idle", "arm_R"]);
  pose(9020, "anticipation", "anticipation", "tense");
  pose(11460, "surprise", "roof_open_hype", "surprised");
  pose(14100, "prize", "photo", "happy", ["prop_trophy", "arm_R_idle"]);
  pose(15400, "hat right", "hat_tip_bow", "happy", ["prop_trophy", "arm_R_idle"]);
  events.push({ at: 16375, label: "prepare", config: { seq: ++seq, prepareName: true, prepareNameAt: 16375 } });
  events.push({ at: 16745, label: "announcement", config: { seq: ++seq,
    prepareName: false, holdForName: true, prepareNameAt: 16375 } });
  line(16765, 1440, "恭喜，測試同事！", true);
  pose(18215, "name nod", "name_nod", "neutral");
  pose(18700, "congratulations", "congrats_bow", "happy");
  pose(20700, "cheer", "double_cheer", "excited", ["arm_L_cheer", "arm_R_cheer"]);
  pose(22700, "groove", "dance_groove", "happy", ["prop_glowstick_L", "prop_glowstick_R"]);
  pose(25450, "festival", "dance_groove", "happy", ["arm_L_cheer", "arm_R_cheer","prop_headband_ganbatte"]);
  pose(28200, "thanks", "photo", "touched", ["arm_both_heart_hollow"]);
  pose(30600, "farewell", "hat_tip_bow", "happy");
  pose(33000, "standby", undefined, "neutral");
  return { duration: 36, events: events.sort((a,b) => a.at - b.at) };
}

if (require.main === module) process.stdout.write(JSON.stringify(paintedShow()));
module.exports = { paintedShow };
