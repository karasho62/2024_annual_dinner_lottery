// Deliberate clicks only. A slider sends one revisioned command on commit,
// never one per pointer sample. Emergency return is always allowed to overtake.
const controls = {
  renderer: { "3d": "三維", "2d": "平面" },
  appearance: { painted: "精繪" },
  mode: { smart: "智能站位", free: "自由活動" },
  x: { ".12": "左側", ".5": "中央", ".88": "右側", auto: "自動" },
  yaw: { "-90": "朝左", "0": "面向觀眾", "90": "朝右", "180": "背向", auto: "自動" },
  cue: { walk: "步行", run: "小跑", turn: "轉身", introduce: "介紹", point: "指引", bow: "鞠躬",
    expect: "期待", surprise: "驚喜", nervous: "緊張", celebrate: "慶祝", jump: "跳躍",
    host: "主持", wave: "揮手", heart: "比心", salute: "脫帽禮", bounce: "律動",
    curtain: "謝幕", idle: "停止動作" }
};
const message = {
  moving: "走位中", blocked: "已在安全邊界停步", hidden: "已讓出台面", ready: "已就位",
  waiting: "確認角色範圍中", fallback: "三維未就緒，使用平面角色"
};
const fallback = {
  unsupported: "此版本不支援精繪", missing: "找不到精繪素材", invalid: "精繪校驗失敗",
  timeout: "精繪載入逾時", render: "精繪顯示失敗", volume: "三維載入失敗"
};
function display(st) {
  const active = st.renderer === "3d" ? "三維" : st.activeAppearance === "painted" ? "精繪" : "平面";
  if (st.requestedAppearance !== "painted") return active;
  if (st.appearanceStatus === "fallback") {
    const reason = Object.hasOwn(fallback, st.fallbackReason) ? fallback[st.fallbackReason] : "精繪未就緒";
    return reason + "，使用" + active + "。按精繪重試";
  }
  if (st.appearanceStatus === "loading") return "載入精繪，使用" + active;
  return active === "精繪" && st.appearanceVersion === "2.6.0" ? "精繪 2.6.0" : active;
}
const tracking = { tracked: "真人跟隨", inferred: "推算中", lost: "暫失追蹤", manual: "手動" };
const valueOf = (kind, value) => kind === "x" || kind === "yaw" ? value === "auto" ? null : Number(value) : value;
const button = (kind, value, name) =>
  '<button type="button" class="btn btn-secondary btn-sm" data-staging="' + kind +
  '" data-value="' + value + '" disabled>' + name + '</button>';
const group = kind => (kind === "yaw" ? ["-90", "0", "90", "180", "auto"] : Object.keys(controls[kind]))
  .map(value => button(kind, value, controls[kind][value])).join("");

export function setupDirectorStage(view, control) {
  const root = document.getElementById("mc-staging");
  root.innerHTML = `
    <div class="mc-floor-heading">
      <div><h3 id="mc-floor-title">角色走位</h3>
        <span role="status" id="mc-floor-status">等待主投影</span></div>
      <div class="mc-floor-buttons">${group("renderer")}${group("appearance")}
        <button type="button" class="btn btn-secondary btn-sm" data-staging="home"
          title="停止動作和位移跟隨，在安全側回到正面。播音不變。" disabled>緊急回位</button>
      </div>
    </div>
    <div id="mc-floor-controls" hidden>
      <div class="mc-floor-pair">
        <div>
          <label for="mc-floor-x">水平位置 <output id="mc-floor-x-label" for="mc-floor-x"></output></label>
          <input id="mc-floor-x" type="range" min="0" max="100" step="1" data-staging="x" disabled>
          <div class="mc-floor-buttons">${group("x")}</div>
        </div>
        <div>
          <label for="mc-floor-yaw">身體朝向 <output id="mc-floor-yaw-label" for="mc-floor-yaw"></output></label>
          <input id="mc-floor-yaw" type="range" min="-180" max="180" step="5" data-staging="yaw" disabled>
          <div class="mc-floor-buttons">${group("yaw")}</div>
        </div>
      </div>
      <div class="mc-floor-buttons">${group("mode")}${button("follow", "true", "跟隨身體位移")}
        <small>向右為正。自由活動仍保護名單與獎品，影片播放時自動退場。</small>
      </div>
      <div class="mc-floor-buttons" role="group" aria-label="預製動作">${group("cue")}</div>
      <small>指定道具與鎖麥優先。雙手比心需空手，脫帽需戴帽並空出左手。讀名時保留口型和高亮。</small>
    </div>`;
  const $ = id => document.getElementById("mc-floor-" + id);
  let busy = 0;
  function describe(kind, value) {
    const label = $(kind + "-label");
    label.textContent = value === null ? "自動" : Math.round(value) + (kind === "x" ? "%" : "°");
  }
  function render(s = view()) {
    const d = s?.director;
    const st = d?.stage;
    const config = d?.staging;
    const cannot = !st?.connected || !config || d.studioDisabled || !s.avatar?.enabled ||
      d.noRig || d.panicked || s.avatar?.slotOverride === "hidden" || s.videos?.active?.active;
    const ready = st?.rigReady && st.renderer === "3d";
    const calibrated = Number.isFinite(st?.stageX) ? Math.round(st.stageX * 100) : null;
    const label = !st?.connected ? "等待主投影" : cannot ? "角色離場" : !st.rigReady ? "連接角色中" :
      [display(st), message[st.movement],
        ready && calibrated != null && "實際位置 " + calibrated + "%",
        ready && d.mode === "full" && tracking[st.tracking3d]].filter(Boolean).join(" · ");
    if ($("status").textContent !== label) $("status").textContent = label;
    $("controls").hidden = !ready;
    $("status").dataset.appearance = st?.activeAppearance || "";
    $("status").dataset.appearanceStatus = st?.appearanceStatus || "";
    $("status").dataset.fallbackReason = st?.fallbackReason || "";
    for (const el of root.querySelectorAll("[data-staging]")) {
      const kind = el.dataset.staging;
      el.disabled = !!cannot || (kind !== "home" && busy > 0) || (!["renderer", "appearance"].includes(kind) && !ready) ||
        (kind === "follow" && d?.mode !== "full" && !config?.follow) ||
        (kind === "cue" && el.dataset.value !== "idle" && d?.active?.kind === "name");
      if (el.tagName !== "BUTTON" || ["cue", "home"].includes(kind)) continue;
      const current = kind === "renderer" || kind === "appearance"
        ? (st?.activeAppearance === "painted" ? "painted" : st?.renderer) : config?.[kind];
      const pressed = kind === "follow" ? !!config?.follow : current === valueOf(kind, el.dataset.value);
      el.setAttribute("aria-pressed", String(pressed));
    }
    for (const kind of ["x", "yaw"]) {
      const slider = $(kind);
      if (document.activeElement === slider && !slider.disabled) continue;
      const current = config?.[kind] == null ? null : config[kind] * (kind === "x" ? 100 : 1);
      slider.value = current ?? (kind === "x" ? calibrated ?? 50 : 0);
      describe(kind, current);
    }
  }
  async function dispatch(el) {
    const d = view()?.director;
    if (!d?.staging || el.disabled) return;
    const kind = el.dataset.staging;
    const value = kind === "follow" ? !d.staging.follow : el.tagName === "INPUT" ?
      Number(el.value) / (kind === "x" ? 100 : 1) : valueOf(kind, el.dataset.value);
    busy++;
    render();
    try {
      await control({ action: "stage-3d", kind, value, expectedPlaybackRevision: d.playbackRevision,
        expectedStagingVersion: d.staging.version });
    } finally { busy--; render(); }
  }
  root.addEventListener("click", event => {
    const el = event.target.closest("button[data-staging]");
    if (el) void dispatch(el);
  });
  root.addEventListener("input", event => {
    if (event.target.matches("input[data-staging]")) describe(event.target.dataset.staging, Number(event.target.value));
  });
  root.addEventListener("change", event => {
    if (event.target.matches("input[data-staging]")) void dispatch(event.target);
  });
  return render;
}
