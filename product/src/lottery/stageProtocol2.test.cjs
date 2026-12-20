const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const { EventEmitter } = require("node:events");
const { resolveAvatarStageViewModel, STAGE_PHASES, resolveKeyAction, shouldSwallowKey } = require("./stageStateMachine.cjs");

test("interactive controls keep native keys unless the draw lock owns them", () => {
  for (const phase of [STAGE_PHASES.STANDBY, STAGE_PHASES.HOLDING, STAGE_PHASES.DRAWING, STAGE_PHASES.ANIMATING]) {
    for (const stageMode of ["lottery", "award"]) {
      for (const videoFullscreen of [false, true]) {
        const context = { stageMode, videoFullscreen };
        const locked = { ...context, drawKeyLocked: true };
        for (const code of ["Space", "Enter", "Escape", "ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown"]) {
          const key = { code, isInteractiveTarget: true };
          assert.equal(resolveKeyAction(phase, key, context), "ignore");
          assert.equal(shouldSwallowKey(phase, key, context), false);
          assert.equal(shouldSwallowKey(phase, key, locked), true);
        }
        assert.equal(shouldSwallowKey(phase, { code: "KeyX", shiftKey: true, isInteractiveTarget: true }, locked), false);
      }
    }
  }
});

const defaultUrl = "http://127.0.0.1:5173/?mode=pet&character=onigiri_mc&stage=1&externalAudio=1&role=stage_primary";

function avatarView(avatar) {
  return resolveAvatarStageViewModel({
    stageState: { avatar: { enabled: true, online: true, ...avatar }, video: { active: false } }
  });
}

test("missing and null Studio URLs default to Protocol 2 standby", () => {
  for (const avatar of [{}, { embedUrl: undefined }, { embedUrl: null }]) {
    const view = avatarView(avatar);
    assert.equal(view.embedUrl, defaultUrl);
    assert.equal(view.shouldMountIframe, true);
    assert.equal(view.visible, true);
    assert.equal(view.pauseRender, false);
    assert.equal(view.slot, "standby");
  }
});

test("S09 blank Studio URLs prevent mounting even with manual standby", () => {
  for (const embedUrl of ["", "   "]) {
    for (const override of [{}, { mode: "manual", slotOverride: "standby" }]) {
      assert.deepEqual(avatarView({ embedUrl, ...override, speakingText: "hello", activeAwardHighlightIndex: 2 }), {
        embedUrl: "", shouldMountIframe: false, visible: false, pauseRender: true,
        slot: "hidden", speakingText: "", activeAwardHighlightIndex: -1
      });
    }
  }
});

test("explicit Studio URL keeps its query after trimming", () => {
  const url = defaultUrl + "&inference=cpu";
  assert.equal(avatarView({ embedUrl: "  " + url + " " }).embedUrl, url);
});

const source = fs.readFileSync(require.resolve("./projection.js"), "utf8")
  .replace(/^import .*createMcAudio.*$/m, "")
  .replace("export function createProjection", "function createProjection");

const noop = () => {};

function eventTarget() {
  const listeners = new EventEmitter();
  return {
    addEventListener: listeners.on.bind(listeners),
    removeEventListener: listeners.off.bind(listeners),
    emit: listeners.emit.bind(listeners),
    remaining: () => listeners.eventNames().reduce((sum, name) => sum + listeners.listenerCount(name), 0)
  };
}

async function mountedProjection({ realMeter = false, ready = true, route = noop, now = () => 100, onStageBounds, onStaging } = {}) {
  const events = [];
  const window = eventTarget();
  const document = eventTarget();
  const mediaDevices = eventTarget();
  mediaDevices.enumerateDevices = async () => [];
  const stream = eventTarget();
  const timers = new Set();
  function schedule(kind) {
    return (callback, delay) => {
      const handle = { kind, callback, delay };
      timers.add(handle);
      return handle;
    };
  }
  const clear = kind => handle => {
    if (handle?.kind === kind) timers.delete(handle);
  };
  const cleanup = [];
  const channel = {
    postMessage: message => cleanup.push([message.type, message.token, message.reason]),
    close() {
      assert.equal(this.onmessage, null);
      cleanup.push("close");
    }
  };
  const iframe = {
    ...eventTarget(),
    contentWindow: {
      postMessage(message) {
        if (message.type === "AVATAR_STAGE_STOP") events.push(message);
      }
    }
  };
  const lease = { primary: true, instanceId: "server", seq: 0, leaseMs: 5000 };
  let presenceStats;
  async function drainPresence() {
    const timer = [...timers].find(t => t.kind === "timeout" && t.delay === 36);
    assert.ok(timer, "expected a pending announce timer");
    timers.delete(timer);
    presenceStats = undefined;
    await timer.callback();
    assert.ok(presenceStats, "expected fresh presence stats");
    return presenceStats;
  }
  const createProjection = vm.runInNewContext(source + "\ncreateProjection", {
    require: id => id === "./frameMeter.cjs" && !realMeter
      ? { frameMeter: () => () => cleanup.push("meter") } : require(id),
    createMcAudio: () => ({
      route,
      active: () => null, quiet: () => true, hide: noop, cut: noop,
      panicCut: () => events.push("panicCut")
    }),
    window, document, navigator: { mediaDevices }, location: { search: "" },
    crypto: { randomUUID: () => "stage" }, performance: { now, getEntriesByType: () => [] },
    URL, URLSearchParams, AbortController, AbortSignal: { timeout: noop },
    BroadcastChannel: class { constructor() { return channel; } },
    fetch: async (url, options) => {
      if (url === "/api/stage/presence") presenceStats = JSON.parse(options.body).stats;
      return { ok: true, json: async () => lease };
    },
    // Drive events directly without scheduling heartbeats or renderer retries.
    setInterval: schedule("interval"), clearInterval: clear("interval"),
    setTimeout: schedule("timeout"), clearTimeout: clear("timeout"),
    requestAnimationFrame: schedule("frame"), cancelAnimationFrame: clear("frame")
  });
  const projection = createProjection({
    iframe, phase: () => "standby", onOwner: noop, onRefresh: noop, onRig: noop, onStageBounds, onStaging,
    onPanic() {
      events.push("onPanic");
      projection.embed("");
    }
  });
  projection.connect(stream);
  stream.emit("connected");
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(projection.owns(), true);
  projection.sync({ avatar: { enabled: true }, showSeq: 1 });
  projection.embed(defaultUrl);
  iframe.emit("load");
  function studioMessage(type, status, extra = {}) {
    window.emit("message", {
      source: iframe.contentWindow, origin: new URL(defaultUrl).origin,
      data: {
        ...extra, type, status, protocol: 2, role: "stage_primary",
        characterId: "onigiri_mc", externalAudio: true, stageInstance: "studio"
      }
    });
  }
  if (ready) studioMessage("AVATAR_STAGE_READY");
  let seq = 0;
  function send(message) {
    stream.emit("mc", { data: JSON.stringify({
      stageId: projection.stageId, instanceId: lease.instanceId, seq: ++seq, showSeq: 2, ...message
    }) });
  }
  return { projection, events, send, iframe, window, document, mediaDevices, stream, timers, cleanup, channel, studioMessage, drainPresence };
}

test("staging accepts only ready, active and matching instances and does not replay directions after loss", async () => {
  const seen = [];
  const stage = await mountedProjection({ ready: false, onStageBounds: m => seen.push(m.type), onStaging: m => seen.push(m.type) });
  const packet = { type: "staging", staging: { version: 1 } };
  stage.send(packet);
  stage.studioMessage("AVATAR_STAGE_BOUNDS");
  assert.deepEqual(seen, []);
  stage.studioMessage("AVATAR_STAGE_READY");
  stage.window.emit("message", { source: stage.iframe.contentWindow, origin: new URL(defaultUrl).origin,
    data: { type: "AVATAR_STAGE_BOUNDS", protocol: 2, role: "stage_primary",
      characterId: "onigiri_mc", externalAudio: true, stageInstance: "previous" } });
  stage.studioMessage("AVATAR_STAGE_BOUNDS");
  stage.send({ ...packet, stageId: "other" });
  stage.send(packet);
  stage.send({ ...packet, seq: 1 });
  stage.send({ type: "revoke" });
  stage.send(packet);
  stage.studioMessage("AVATAR_STAGE_BOUNDS");
  assert.deepEqual(seen, ["AVATAR_STAGE_READY", "AVATAR_STAGE_BOUNDS", "staging"]);
});

test("device refresh pairs local outputs with Studio camera IDs and retains both selections", async () => {
  const stage = await mountedProjection();
  const camera = { kind: "videoinput", id: "studio", label: "Camera" };
  stage.studioMessage("AVATAR_STAGE_STATUS", "camera-devices", { devices: [camera] });
  stage.mediaDevices.enumerateDevices = async () => [
    { kind: "audiooutput", deviceId: "pa", label: "PA" },
    { kind: "videoinput", deviceId: "different-origin", label: "Camera" },
    { kind: "unknown", deviceId: "other" }
  ];
  stage.send({ type: "operator", action: "refresh-devices" });
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual((await stage.drainPresence()).devices, [
    { kind: "audiooutput", id: "pa", label: "PA" }, camera
  ]);
  stage.send({ type: "operator", action: "set-devices", output: "pa", camera: "studio" });
  await new Promise(resolve => setImmediate(resolve));
  const stats = await stage.drainPresence();
  assert.deepEqual(stats.selected, { output: "pa", camera: "studio" });
  assert.equal(stats.output, "PA");
});

async function setDevicesWarning(stage) {
  stage.send({ type: "operator", action: "set-devices", output: "pa" });
  await new Promise(resolve => setImmediate(resolve));
  return (await stage.drainPresence()).warning;
}

test("set-devices translates browser routing errors by name", async () => {
  for (const [name, message, expected] of [
    ["NotAllowedError", "Permission denied", "未授權切換播音輸出裝置，請在主投影核對瀏覽器權限"],
    ["NotFoundError", "Requested device not found", "找不到所選播音輸出裝置，請重新掃描裝置"],
    ["NotReadableError", "Device busy", "無法啟用所選播音輸出裝置，請檢查是否被其他程式佔用"],
    ["AbortError", "Operation aborted", "切換播音輸出裝置已中斷，請再試一次"],
    ["InvalidStateError", "Invalid state", "播音輸出裝置狀態未就緒，請先在主投影啟用音訊再重試"]
  ]) {
    const stage = await mountedProjection({ async route() { throw new DOMException(message, name); } });
    const warning = await setDevicesWarning(stage);
    assert.equal(warning, expected, name);
    assert.doesNotMatch(warning, /[a-z]/i);
  }
});

test("set-devices preserves local audio guidance", async () => {
  for (const message of ["請先喺主投影按一下啟用音訊", "此瀏覽器只支援系統預設輸出"]) {
    const stage = await mountedProjection({ async route() { throw new Error(message); } });
    assert.equal(await setDevicesWarning(stage), message);
  }
});

test("set-devices uses safe fallback for unknown errors and clears it on success", async () => {
  for (const err of [new Error("Unknown Chromium sink failure"), new DOMException("Oops", "UnknownError"), null, undefined, {}]) {
    let fail = true;
    const stage = await mountedProjection({ async route() { if (fail) throw err; } });
    assert.equal(await setDevicesWarning(stage), "切換播音輸出裝置失敗，請核對裝置及權限");
    fail = false;
    assert.equal(await setDevicesWarning(stage), "");
  }
});

async function checkNotReady(status, detail, warning) {
  const stage = await mountedProjection();
  stage.studioMessage("AVATAR_STAGE_NOT_READY", status, { detail });
  const stats = await stage.drainPresence();
  assert.equal(stats.rigReady, false);
  assert.equal(stats.warning, warning, status + " / " + String(detail));
}

test("NOT_READY distinguishes renderer interruption and reload from generic failure", async () => {
  await checkNotReady("context-lost", undefined, "角色畫面中斷，等候首幀");
  await checkNotReady("unloading", undefined, "角色重新載入，等候首幀");
  await checkNotReady("registration-reconnecting", undefined, "角色載入失敗");
});

test("registration reconnect and recovery keep the renderer running", async () => {
  const stage = await mountedProjection();
  for (const status of ["ready", "registration-restored"]) {
    stage.studioMessage("AVATAR_STAGE_STATUS", "registration-reconnecting", { detail: "attempt-1" });
    const reconnecting = await stage.drainPresence();
    assert.equal(reconnecting.warning, "角色連線中斷，正在自動重連");
    assert.equal(reconnecting.rigReady, true);
    stage.studioMessage("AVATAR_STAGE_STATUS", status);
    const recovered = await stage.drainPresence();
    assert.equal(recovered.warning, "");
    assert.equal(recovered.rigReady, true);
    assert.equal(stage.events.some(event => event.type === "AVATAR_STAGE_STOP"), false);
  }
});

test("ready status preserves unrelated renderer failures", async () => {
  const stage = await mountedProjection();
  stage.studioMessage("AVATAR_STAGE_NOT_READY", "error", { detail: "duplicate-primary" });
  stage.studioMessage("AVATAR_STAGE_STATUS", "ready");
  const stats = await stage.drainPresence();
  assert.equal(stats.warning, "角色載入失敗（duplicate-primary）");
  assert.equal(stats.rigReady, false);
});

test("registration loss escalates a reconnect warning to renderer failure", async () => {
  const stage = await mountedProjection();
  stage.studioMessage("AVATAR_STAGE_STATUS", "registration-reconnecting");
  assert.equal((await stage.drainPresence()).rigReady, true);
  stage.studioMessage("AVATAR_STAGE_NOT_READY", "error", { detail: "registration-lost" });
  const stats = await stage.drainPresence();
  assert.equal(stats.rigReady, false);
  assert.equal(stats.warning, "角色載入失敗（registration-lost）");
});

test("presence preserves Studio error codes through the 40-character limit", async () => {
  for (const detail of ["duplicate-primary", "registration-lost", "registration-failed",
    "rig-timeout", "render-failed", "rig-load-failed", "unknown-character", "a".repeat(40)]) {
    await checkNotReady("error", detail, "角色載入失敗（" + detail + "）");
  }
});

test("presence omits invalid error details and details on unknown statuses", async () => {
  for (const detail of ["", "a".repeat(41), "<script>x</script>", "UPPER-CASE", "under_score",
    "bad · sep", "bad space", "code1", null, undefined, 123, {}]) {
    await checkNotReady("error", detail, "角色載入失敗");
  }
  await checkNotReady("unknown", "duplicate-primary", "角色載入失敗");
});

test("presence combines hidden tab and rig warnings, then clears on visible READY", async () => {
  const stage = await mountedProjection();
  stage.document.hidden = true;
  stage.studioMessage("AVATAR_STAGE_NOT_READY", "error", { detail: "duplicate-primary" });
  const failed = await stage.drainPresence();
  assert.equal(failed.rigReady, false);
  assert.equal(failed.warning, "主投影分頁已隱藏，請切回舞台畫面 · 角色載入失敗（duplicate-primary）");
  stage.document.hidden = false;
  stage.studioMessage("AVATAR_STAGE_READY");
  const recovered = await stage.drainPresence();
  assert.equal(recovered.rigReady, true);
  assert.equal(recovered.warning, "");
});

for (const reason of ["pagehide", "manual"]) {
  test(reason + " releases projection resources exactly once", async () => {
    const stage = await mountedProjection();
    const { projection, window, document, iframe, mediaDevices, stream, timers, channel, cleanup } = stage;
    const other = eventTarget();
    projection.connect(other);
    const targets = [window, document, iframe, mediaDevices, stream, other];
    assert.deepEqual(targets.map(target => target.remaining()), [2, 1, 1, 1, 3, 3]);
    const preview = reason === "pagehide";
    if (preview) {
      stage.studioMessage("AVATAR_STAGE_STATUS", "camera-started");
      channel.onmessage({ data: { type: "preview-heartbeat", enabled: true, token: "preview1" } });
    } else {
      stage.send({ type: "operator", action: "preload-tracking" });
    }
    stage.send({ type: "play", page: 3 });
    const delays = kind => [...timers].filter(t => t.kind === kind).map(t => t.delay).sort((a, b) => a - b);
    assert.deepEqual(delays("interval"), [250]);
    assert.deepEqual(delays("timeout"), preview ? [36, 2200, 2500, 4650] : [36, 2500, 4650, 20000]);
    if (preview) window.emit("pagehide");
    else projection.destroy(reason);
    const expected = preview ? [["preview-stopped", "preview1", reason], "meter", "close"] : ["meter", "close"];
    function assertReleased() {
      assert.equal(projection.owns(), false);
      assert.equal(timers.size, 0);
      assert.deepEqual(cleanup, expected);
      assert.equal(channel.onmessage, null);
      for (const target of targets) assert.equal(target.remaining(), 0);
    }
    assertReleased();
    projection.destroy();
    projection.connect(other);
    assertReleased();
  });
}

test("destroy ends the local panic wait without aborting the server request", async () => {
  const { projection, timers } = await mountedProjection();
  let signal;
  const pending = projection.panic(requestSignal => {
    signal = requestSignal;
    return new Promise(noop);
  });
  assert.ok([...timers].some(t => t.delay === 4500));
  projection.destroy();
  assert.equal(timers.size, 0);
  await pending;
  assert.equal(signal.aborted, false);
});

test("destroy cancels the pending iframe probe and the real meter without a disposer", async () => {
  const { projection, timers, document } = await mountedProjection({ realMeter: true, ready: false });
  assert.equal(document.remaining(), 2);
  const frame = [...timers].find(t => t.kind === "frame");
  assert.ok(frame);
  assert.ok([...timers].some(t => t.delay === 3700));
  projection.destroy();
  assert.equal(document.remaining(), 0);
  assert.equal(timers.size, 0);
  frame.callback(100);
  assert.equal(timers.size, 0);
});

for (const [name, trigger] of [
  ["local panic", ({ projection }) => projection.panic()],
  ["disabled snapshot", ({ projection }) => projection.sync({ avatar: { enabled: false }, showSeq: 2 })],
  ["SSE panic", ({ send }) => send({ type: "stop", panic: true })]
]) {
  test(name + " posts panic stop before synchronous iframe teardown", async () => {
    const stage = await mountedProjection();
    const result = trigger(stage);
    const [cut, stop, callback] = stage.events;
    assert.equal(stage.events.length, 3);
    assert.equal(cut, "panicCut");
    assert.equal(stop.type, "AVATAR_STAGE_STOP");
    assert.equal(stop.stopCamera, true);
    assert.equal(stop.panic, true);
    assert.equal(stop.stageInstance, "studio");
    assert.equal(callback, "onPanic");
    assert.equal(stage.iframe.src, "about:blank");
    await result;
  });
}

for (const [name, message, stopCamera] of [
  ["ordinary SSE stop", { type: "stop", panic: false }, false],
  ["noRig", { type: "config", config: { noRig: true } }, true],
  ["lease revocation", { type: "revoke" }, true]
]) {
  test(name + " omits the panic flag", async () => {
    const { events, send } = await mountedProjection();
    send(message);
    assert.equal(events.length, 1);
    assert.equal(events[0].type, "AVATAR_STAGE_STOP");
    assert.equal(events[0].stopCamera, stopCamera);
    assert.equal(Object.hasOwn(events[0], "panic"), false);
  });
}

test("tracking only forwards bounded scalars, expires stalled cues and clears on camera loss", async () => {
  let time = 100;
  const h = await mountedProjection({ now: () => time });
  const status = (status, tracking) => h.studioMessage("AVATAR_STAGE_STATUS", status, { tracking });
  const sample = { activeGesture: "wave", activeGestureLabel: "揮\0手", activeFaceCue: "wink",
    activeFaceCueLabel: "a".repeat(60), autoGestureSwap: false, micLocked: true, previewMode: "video",
    fps: [12345], frameAgeMs: 16, hands: [12345], bytes: [12345], landmarks: [12345], overlayLandmarks: [12345] };
  status("camera-started");
  status("tracking", sample);
  const stats = await h.drainPresence();
  assert.equal(stats.activeGestureLabel, "揮手");
  assert.equal(stats.activeFaceCueLabel.length, 48);
  assert.equal(stats.autoGestureSwap, false);
  assert.equal(stats.micLocked, true);
  assert.equal(stats.previewMode, "video");
  assert.doesNotMatch(JSON.stringify(stats), /12345|landmarks|bytes/);
  time += 2501;
  h.studioMessage("AVATAR_STAGE_STATUS", "camera-devices", { devices: [] });
  assert.equal((await h.drainPresence()).activeGesture, "");
  for (const extra of [{ frameAgeMs: 1501 }, { active: false }, { activeGesture: "?", activeFaceCue: "bad id" }]) {
    status("tracking", sample);
    status("tracking", { ...sample, ...extra });
    const stale = await h.drainPresence();
    assert.equal(stale.activeGestureLabel, "");
    assert.equal(stale.activeFaceCue, "");
  }
  status("camera-error", sample);
  const stopped = await h.drainPresence();
  assert.equal(stopped.previewMode, "");
  assert.equal(stopped.activeGesture, "");
  assert.equal(stopped.micLocked, undefined);
});

test("late tracking after renderer loss cannot repopulate cleared telemetry", async () => {
  const stage = await mountedProjection();
  const tracking = { activeFaceCue: "wink", activeFaceCueLabel: "眨眼", previewMode: "video", micLocked: true };
  stage.studioMessage("AVATAR_STAGE_STATUS", "camera-started", { tracking });
  assert.equal((await stage.drainPresence()).activeFaceCue, "wink");
  stage.studioMessage("AVATAR_STAGE_NOT_READY", "context-lost");
  stage.studioMessage("AVATAR_STAGE_STATUS", "camera-started", { tracking });
  const lost = await stage.drainPresence();
  assert.equal(lost.cameraActive, false);
  assert.equal(lost.previewMode, "");
  assert.equal(lost.activeFaceCue, "");
  assert.equal(lost.micLocked, undefined);
});

// The auto-probe clock starts when the parent requests the iframe. The
// character's local 1.4s atlas budget starts after Studio has mounted.
async function coldProjection() {
  let time = 0;
  const stage = await mountedProjection({ ready: false, now: () => time });
  const { timers, iframe } = stage;
  const posted = [], targets = [], configs = [], reloads = [];
  iframe.contentWindow.postMessage = m => {
    posted.push(m.type);
    targets.push(m.stageInstance);
    if (m.type === "AVATAR_STAGE_CONFIG") configs.push(m);
  };
  Object.defineProperty(iframe, "src", { set(value) { reloads.push([time, value]); } });
  const seek = at => { time = at; };
  const timeout = delay => [...timers].find(h => h.kind === "timeout" && h.delay === delay);
  const fire = (delay, at) => {
    seek(at);
    const h = timeout(delay);
    assert.ok(h, "missing probe at " + at + " after " + delay);
    timers.delete(h);
    h.callback();
  };
  const renew = async at => {
    seek(at);
    [...timers].find(h => h.kind === "interval" && h.delay === 250).callback();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(stage.projection.owns(), true);
  };
  const mount = at => { seek(at); stage.studioMessage("AVATAR_STAGE_MOUNT"); };
  return { ...stage, seek, fire, timeout, renew, mount, posted, targets, configs, reloads };
}

test("late Studio mount gets one bounded atlas fallback without aborting its first draw", async t => {
  const h = await coldProjection();
  t.after(() => h.projection.destroy());
  h.mount(3250);
  h.mount(3360);
  await h.renew(3480);
  h.fire(3700, 3700);
  assert.deepEqual(h.posted, ["AVATAR_STAGE_PING"]);
  const deferred = h.timeout(1550);
  assert.ok(deferred);
  h.seek(4720);
  h.studioMessage("AVATAR_STAGE_READY");
  assert.equal(h.timers.has(deferred), false);
  deferred.callback();
  assert.equal(h.posted.filter(id => id === "AVATAR_STAGE_RETRY").length, 0);
  assert.equal((await h.drainPresence()).rigReady, true);
  assert.deepEqual(h.reloads, []);
});

test("late mount never moves the 6.5s reload or the 9.3s final warning", async t => {
  const h = await coldProjection();
  t.after(() => h.projection.destroy());
  h.mount(3200);
  await h.renew(3500);
  h.fire(3700, 3700);
  h.mount(4640);
  h.fire(1500, 5400); // Delayed timer. Deduct the actual elapsed time.
  assert.deepEqual(h.posted, ["AVATAR_STAGE_PING", "AVATAR_STAGE_RETRY"]);
  assert.deepEqual(h.targets, [undefined, "studio"]); // Ignore this retry if the child navigates during delivery.
  await h.renew(5800);
  h.fire(1100, 6500);
  assert.deepEqual(h.reloads, [[6500, defaultUrl]]);
  await h.renew(7800);
  h.fire(2800, 9300);
  assert.match((await h.drainPresence()).warning, /尚未收到飯糰首幀/);
});

test("a replacement Studio never receives the previous instance's deferred retry", async t => {
  const h = await coldProjection();
  t.after(() => h.projection.destroy());
  h.mount(3500);
  h.fire(3700, 3700);
  await h.renew(4120);
  h.seek(5200);
  h.window.emit("message", {
    source: h.iframe.contentWindow, origin: new URL(defaultUrl).origin,
    data: { type: "AVATAR_STAGE_MOUNT", protocol: 2, role: "stage_primary",
      characterId: "onigiri_mc", externalAudio: true, stageInstance: "new" }
  });
  h.mount(5450); // Superseded instance tries to report a late mount.
  h.fire(1800, 5500);
  assert.deepEqual(h.posted, ["AVATAR_STAGE_PING"]);
  h.fire(1000, 6500);
  assert.deepEqual(h.reloads, [[6500, defaultUrl]]);
});

test("an overdue mount timer goes directly to reload without a stale retry", async t => {
  const h = await coldProjection();
  t.after(() => h.projection.destroy());
  h.mount(3600);
  h.fire(3700, 3700);
  await h.renew(4200);
  h.fire(1900, 6510);
  assert.deepEqual(h.posted, ["AVATAR_STAGE_PING", "AVATAR_STAGE_PING"]);
  assert.deepEqual(h.reloads, [[6510, defaultUrl]]);
});

test("absent, early, untrusted and failed mounts keep the existing probe schedule", async t => {
  for (const reason of ["absent", "early", "foreign", "failed"]) {
    const h = await coldProjection();
    t.after(() => h.projection.destroy());
    if (reason === "early") h.mount(400);
    if (reason === "foreign") {
      h.seek(3450);
      h.window.emit("message", {
        source: h.iframe.contentWindow, origin: "https://unrelated.invalid",
        data: { type: "AVATAR_STAGE_MOUNT", protocol: 2, role: "stage_primary",
          characterId: "onigiri_mc", externalAudio: true, stageInstance: "other" }
      });
    }
    if (reason === "failed") {
      h.mount(3300);
      h.studioMessage("AVATAR_STAGE_NOT_READY", "error", { detail: "rig-load-failed" });
      h.mount(3500);
    }
    h.fire(3700, 3700);
    assert.deepEqual(h.posted, ["AVATAR_STAGE_PING", "AVATAR_STAGE_RETRY"], reason);
    assert.deepEqual(h.targets, [undefined, undefined], reason);
    assert.ok(h.timeout(2800));
  }
});

test("lease expiry, manual retry, teardown and unmount discard a pending retry", async t => {
  for (const reason of ["expired", "operator", "destroy", "unmount"]) {
    const h = await coldProjection();
    t.after(() => h.projection.destroy());
    h.mount(3150);
    h.fire(3700, 3700);
    const timer = h.timeout(1450);
    assert.ok(timer);
    h.seek(4120);
    if (reason === "operator") {
      h.send({ type: "operator", action: "retry-rig" });
      assert.deepEqual(h.reloads, [[4120, defaultUrl]]);
      assert.ok(h.timeout(3700));
    } else if (reason === "destroy") h.projection.destroy();
    else if (reason === "unmount") h.projection.embed("");
    if (reason === "expired") {
      h.fire(1450, 5150);
      assert.equal(h.projection.owns(), false);
    } else {
      assert.equal(h.timers.has(timer), false);
      timer.callback();
    }
    assert.equal(h.posted.includes("AVATAR_STAGE_RETRY"), false, reason);
  }
});

test("automatic reload retires the old Studio before it can acknowledge a queued ping", async t => {
  for (const recovery of ["none", "mount", "ready", "unloading"]) {
    const h = await coldProjection();
    t.after(() => h.projection.destroy());
    h.mount(3250);
    await h.renew(3500);
    h.fire(3700, 3700);
    h.fire(1550, 5250);
    await h.renew(5850);
    // This test has only a fake postMessage sink, no browser or devices.
    h.projection.sync({ avatar: { enabled: true }, director: { mode: "upper" }, showSeq: 1 });
    h.send({ type: "operator", action: "reconnect-camera", mode: "upper" });
    h.fire(1250, 6500);
    assert.match((await h.drainPresence()).warning, /角色重新載入/);
    assert.deepEqual(h.reloads, [[6500, defaultUrl]]);

    // The WindowProxy survives a navigation. These messages still match
    // the source and origin, but belong to the document being replaced.
    h.seek(6501);
    h.studioMessage("AVATAR_STAGE_READY");
    if (recovery === "unloading") h.studioMessage("AVATAR_STAGE_NOT_READY", "unloading");
    h.mount(6505);
    assert.equal(h.posted.includes("AVATAR_STAGE_CONFIG"), false, recovery);
    assert.ok(h.timeout(2800), recovery);
    const fresh = type => h.window.emit("message", {
      source: h.iframe.contentWindow, origin: new URL(defaultUrl).origin,
      data: { type, protocol: 2, role: "stage_primary",
        characterId: "onigiri_mc", externalAudio: true, stageInstance: "fresh" }
    });
    if (recovery !== "none") {
      h.seek(6990);
      fresh("AVATAR_STAGE_MOUNT");
    }
    await h.renew(7800);
    if (recovery === "ready") {
      h.seek(8010);
      fresh("AVATAR_STAGE_READY");
      assert.equal(h.timeout(2800), undefined);
      assert.equal((await h.drainPresence()).rigReady, true);
      assert.equal(h.targets[h.posted.indexOf("AVATAR_STAGE_CONFIG")], "fresh");
      assert.equal(h.configs.some(c => c.startCamera), false);
    } else {
      h.fire(2800, 9300);
      const state = await h.drainPresence();
      assert.equal(state.rigReady, false);
      assert.match(state.warning, /尚未收到飯糰首幀/);
    }
  }
});
