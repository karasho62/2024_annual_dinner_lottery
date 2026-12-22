const { parseBounds, geometry, lanes, plan, advance, journey } = require("./stageFloor.cjs");

const fixed = { feet: [.5, .93], box: [0, 0, 1, 1], tracking3d: "manual", moveX: null };
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
const validRenderer = r => r === "3d" || r === "2d";

// All transforms are in the parent stage. Studio owns the skinned pose and
// local floor contact, so yaw and jumping never relocate the stage anchor.
export function createStagePlacement(dom, post, moved, relayout) {
  const slot = dom.avatarStageSlot;
  const query = new URLSearchParams(location.search);
  const startup = query.get("renderer") === "3d" ? "3d" : "2d";
  const startPainted = query.get("renderer") === "2d" && query.get("appearance") === "painted";
  let appearance, mountedSrc, mountedUrl, hatBlockReason;
  let settings = { version: -1, mode: "smart" };
  let epoch, renderer, fallback, visible, active, scene, handoff, lockedSide, reading, mode, freshAt;
  let pose = fixed, tracked, x, footX, velocity = 0, lastAt, urgentUntil = 0;
  let did = -1, cue, serial = 0, motion, sent, trip, lastAction, lastTransform;
  let raf, layoutAt = 0, queueAt = 0, boxes, movement, dead = false, maskedUntil = 0;

  function requested() { return validRenderer(settings.renderer) ? settings.renderer : startup; }
  function wantsPainted(config = settings) {
    return validRenderer(config?.renderer)
      ? config.renderer === "2d" && config.appearance === "painted" : startPainted;
  }
  function url(src, config) {
    // Snapshot on mount only. Live changes leave the lease, audio and iframe intact.
    if (!src) {
      mountedSrc = mountedUrl = undefined;
      return src;
    }
    if (src === mountedSrc) return mountedUrl;
    mountedSrc = src;
    const mode = validRenderer(config?.renderer) ? config.renderer : startup;
    mountedUrl = src;
    if (mode === "3d" || wantsPainted(config)) {
      const embed = new URL(src, location.href);
      embed.searchParams.set("renderer", mode);
      if (wantsPainted(config)) embed.searchParams.set("appearance", "painted");
      mountedUrl = embed.href;
    }
    return mountedUrl;
  }
  function wake() {
    if (!dead && !raf && visible) raf = requestAnimationFrame(paint);
  }
  function accept(data, live = false) {
    const incoming = data?.staging;
    if (!incoming || !Number.isSafeInteger(incoming.version) || incoming.version < settings.version) return;
    settings = incoming;
    if (live && incoming.version > did) {
      did = incoming.version;
      if (data.reset) {
        urgentUntil = data.retry !== undefined ? 0 : performance.now() + 3000;
        cue = motion = tracked = undefined;
      }
      if (data.cue && !reading) {
        cue = { ...data.cue, id: "director-" + ++serial, until: performance.now() + data.cue.durationMs };
        if (data.cue.action === "idle") cue = undefined;
      }
    }
    wake();
  }
  function bounds(data) {
    if (!validRenderer(data.renderer)) return;
    if (typeof data.fallback === "boolean") fallback = data.fallback;
    // BOUNDS updates geometry only. READY / renderer-changed acknowledge a
    // particular local appearance; older Studios can still show classic 2D.
    if (data.type !== "AVATAR_STAGE_BOUNDS") {
      const acknowledged = data.requestedAppearance;
      const legacy = !["3d", "painted", "classic"].includes(acknowledged);
      const active = data.renderer === "3d" ? "3d" :
        data.activeAppearance === "painted" && data.appearanceVersion === "2.6.0" ? "painted" : "classic";
      if (active === "painted") slot.dataset.appearance = "painted";
      else if (slot.dataset?.appearance) delete slot.dataset.appearance;
      appearance = {
        active, acknowledged, legacy,
        status: ["ready", "loading", "fallback"].includes(data.appearanceStatus) ? data.appearanceStatus : undefined,
        reason: ["unsupported", "missing", "invalid", "timeout", "render", "volume"].includes(data.fallbackReason)
          ? data.fallbackReason : undefined
      };
    }
    if (renderer !== data.renderer) {
      renderer = data.renderer;
      // Presence may sample this renderer before its first floor layout.
      movement = "waiting";
      freshAt = null;
      pose = fixed;
      lastTransform = undefined;
      layoutAt = 0;
      if (lockedSide) relayout();
    }
    if (data.type === "AVATAR_STAGE_BOUNDS") {
      hatBlockReason = ["no-hat", "hands-busy", "hand-transition"].includes(data.hatBlockReason) ? data.hatBlockReason : undefined;
    }
    if (data.type === "AVATAR_STAGE_BOUNDS" && renderer === "3d") {
      const parsed = parseBounds(data);
      if (!parsed) return;
      pose = parsed;
      freshAt = performance.now();
      // Keep the last valid position during a tracking dropout. Never
      // integrate moveX as velocity or let a stale keypoint take control.
      if (pose.tracking3d === "tracked" && pose.moveX !== null && mode === "full") {
        if (tracked == null || Math.abs(pose.moveX - tracked) > .025) tracked = pose.moveX;
      }
    }
    wake();
  }
  function clean() {
    if (!active) return;
    active = false;
    maskedUntil = 0;
    delete slot.dataset.floor;
    delete slot.dataset.floorState;
    slot.style.removeProperty("transform");
    slot.style.removeProperty("visibility");
    for (const worker of dom.workerLine.children) worker.classList.remove("behind-host");
    lastTransform = undefined;
    moved();
  }
  function sync(view, vm, ready, show, nextScene) {
    if (epoch !== view?.serverEpoch) {
      epoch = view?.serverEpoch;
      settings = { version: -1, mode: "smart" };
      did = -1;
      sent = cue = motion = tracked = undefined;
    }
    accept(view?.director);
    reading = !!view?.director?.readingName;
    mode = view?.director?.mode;
    if (mode !== "full") tracked = undefined;
    if (reading) cue = undefined;
    if (!ready) {
      sent = cue = renderer = fallback = appearance = motion = tracked = freshAt = hatBlockReason = undefined;
      if (slot.dataset?.appearance) delete slot.dataset.appearance;
      pose = fixed;
    }
    visible = show;
    const list = nextScene === "names" || nextScene === "cover";
    if (list && !lockedSide) lockedSide = vm.slot === "corner-left" ||
      ((x ?? settings.x ?? .9) < .45 && view?.avatar?.slotOverride !== "corner-right") ? "left" : "right";
    if (!list) lockedSide = undefined;
    scene = nextScene;
    handoff = vm.slot;
    layoutAt = 0;
    if (!visible) {
      lastAt = cue = motion = sent = undefined;
      velocity = 0;
      clean();
    } else {
      wake();
    }
  }
  function collect(now) {
    // Use the entire reserved results column, including gaps between moving
    // cards. A page transition cannot open a temporary shortcut through names.
    const result = [];
    const list = scene === "names" || scene === "cover";
    const include = el => {
      if (el && !el.hidden) {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) result.push(r);
      }
    };
    if (list) {
      const root = document.documentElement;
      const lane = parseFloat(root.style.getPropertyValue("--projection-lane"));
      result.push({ top: 0, bottom: innerHeight, left: lockedSide === "left" ? lane : 0,
        right: lockedSide === "left" ? innerWidth : innerWidth - lane });
      const panel = !dom.awardCover.hidden && scene === "cover" ? dom.awardCover :
        !dom.awardReveal.hidden ? dom.awardReveal : dom.winnerReveal;
      for (const el of panel.querySelectorAll(".winner-card, .reveal-title-box, .award-cover-card, .award-page-pill")) include(el);
    } else {
      include(dom.stagePrizeBoard);
      include(dom.stagePrizeTitle);
      for (const el of document.querySelectorAll(".topbar,.footer,.scene-caption")) include(el);
    }
    if (!dom.videoStage.classList.contains("is-hidden")) include(dom.videoFrame);
    if (!dom.toast.classList.contains("is-hidden")) include(dom.toast);
    include(dom.stageUnlockBtn);
    include(dom.stageKeyLockBadge);
    boxes = result;
    layoutAt = now + 130;
  }
  function command(now, dx, frameWidth, speed) {
    if (cue && now >= cue.until) cue = undefined;
    const destination = Math.round((x + dx) * innerWidth);
    const walk = !cue && !reading && !(settings.follow && mode === "full") &&
      Math.abs(dx) > (trip ? .00035 : .016);
    const action = cue?.action || (walk ? now < urgentUntil ? "run" : "walk" : "idle");
    const id = cue?.id || (walk ? action + ":" + destination : action);
    const yaw = settings.yaw ?? (walk ? Math.sign(dx) * 66 : 0);
    if (lastAction !== id || !motion) {
      lastAction = id;
      motion = cue?.id || "move-" + ++serial;
      trip = walk ? journey(dx * innerWidth, velocity, innerWidth, frameWidth, speed) : undefined;
    }
    const avatar3d = { renderer: requested(), yaw, followYaw: settings.yaw == null && !walk,
      action, actionId: motion, durationMs: cue?.durationMs || 0, ...trip,
      ...(wantsPainted() && { appearance: "painted" }) };
    const key = JSON.stringify(avatar3d);
    if (sent === key) return;
    sent = key;
    post({ type: "AVATAR_STAGE_3D", avatar3d });
  }
  function paint(now) {
    raf = undefined;
    if (!visible || dead) return;
    const duration = lastAt == null ? 0 : now - lastAt;
    lastAt = now;
    if (renderer !== "3d") {
      if (requested() === "3d" || settings.renderer === "2d" || wantsPainted()) command(now, 0);
      clean();
      return;
    }
    if (requested() !== "3d") command(now, 0);
    const width = innerWidth, height = innerHeight;
    if (!active) {
      slot.dataset.floor = "on";
      active = true;
      layoutAt = 0;
    }
    if (now >= layoutAt || !boxes) collect(now);
    const fresh = freshAt != null && now - freshAt < 650;
    const body = geometry(width, height, fresh ? pose : fixed);
    const direction = lockedSide || (handoff === "corner-left" ? "left" : "right");
    const occupancy = lanes(width, height, body, boxes);
    const target = settings.follow && tracked != null ? .5 + .395 * tracked :
      settings.x ?? (settings.mode === "free" && !lockedSide ? .5 :
        direction === "left" ? .105 : scene === "shop" ? .84 : .895);
    const route = plan(occupancy, target * width, x == null ? undefined : x * width);
    if (!route) {
      // Never shrink, teleport in view or cross protected content. If no
      // corridor is available, the audio can continue with the actor in wings.
      slot.style.visibility = "hidden";
      movement = slot.dataset.floorState = "hidden";
      x = undefined;
      velocity = 0;
      command(now, 0);
      return;
    }
    if (route.reenter || x == null) {
      // The layout itself replaced the current spot with protected content.
      // Re-enter only after the old location is fully masked.
      if (route.reenter) {
        slot.style.visibility = "hidden";
        movement = slot.dataset.floorState = "hidden";
        x = undefined;
        velocity = 0;
        // Let the incoming panel take the frame before revealing the new
        // lane. One invisible refresh still looks like a jump on a fast screen.
        maskedUntil = now + 190;
        wake();
        return;
      }
      if (now < maskedUntil) {
        wake();
        return;
      }
      x = route.target / width;
      velocity = 0;
      if (slot.style.visibility === "hidden") {
        slot.animate?.([{ opacity: 0 }, { opacity: 1 }], { duration: 230 });
      }
      slot.style.removeProperty("visibility");
    }
    const speed = now < urgentUntil ? .56 : cue?.action === "run" ? .40 : .205;
    const next = advance(x * width, route.target, velocity, duration, width, speed);
    x = next.x / width;
    footX = (next.x + body.footOffset) / width;
    velocity = next.velocity;
    const dx = route.target / width - x;
    movement = !fresh ? "waiting" : Math.abs(dx) > .003 ? "moving" : route.constrained ? "blocked" : "ready";
    slot.dataset.floorState = movement;
    const transform = "translate3d(" + (next.x - body.x).toFixed(2) + "px," +
      (body.floor - body.y).toFixed(2) + "px,0) scale(" + body.w / 480 + ")";
    if (transform !== lastTransform) {
      lastTransform = transform;
      slot.style.transform = transform;
      moved();
    }
    if (!lockedSide && now >= queueAt) {
      // Fade whole background actors, never a hard cut through a hand. Include
      // the moving edge of the current pose over the next 150 ms.
      const a = next.x + body.pose[0] + Math.min(0, velocity * .15);
      const b = next.x + body.pose[2] + Math.max(0, velocity * .15);
      const workers = Array.from(dom.workerLine.children, el => [el, el.getBoundingClientRect()]);
      for (const [el, r] of workers) {
        const margin = el.classList.contains("behind-host") ? width * .012 : 0;
        el.classList.toggle("behind-host", r.right > a - margin && r.left < b + margin);
      }
      queueAt = now + 80;
    }
    command(now, dx, body.w, speed);
    if (Math.abs(dx) > .00001 || cue) wake();
  }
  function movementStatus() {
    if (!visible) return "hidden";
    if (renderer === "3d") return movement;
    // The 2D actor has no floor animation. Report its live load status
    // even when a retry or another failure arrives between frames.
    if (requested() !== "3d") return "ready";
    return fallback ? "fallback" : "waiting";
  }
  function appearanceStats() {
    if (!renderer) return {};
    const requestedAppearance = wantsPainted() ? "painted" : requested() === "3d" ? "3d" : "classic";
    const activeAppearance = renderer === "3d" ? "3d" : appearance?.active === "painted" ? "painted" : "classic";
    const rejected = requestedAppearance === "painted" && appearance?.legacy;
    const confirmedFailure = appearance?.acknowledged === requestedAppearance && appearance?.status === "fallback";
    const failed = rejected || confirmedFailure || (requestedAppearance === "3d" && fallback);
    return { requestedAppearance, activeAppearance,
      appearanceStatus: failed ? "fallback" : requestedAppearance === activeAppearance ? "ready" : "loading",
      ...(activeAppearance === "painted" && { appearanceVersion: "2.6.0", hatBlockReason }),
      ...(failed && { fallbackReason: rejected ? "unsupported" : appearance?.reason ||
        (requestedAppearance === "painted" ? "render" : "volume") }) };
  }
  return {
    url, sync, bounds,
    command: m => accept(m, true),
    side: () => renderer === "3d" ? lockedSide : null,
    stats: () => ({ renderer, ...appearanceStats(), movement: movementStatus(),
      stageX: active && x != null ? footX : undefined,
      tracking3d: active && mode === "full" ? (performance.now() - freshAt > 650 ? "lost" : pose.tracking3d) : "manual" }),
    resize() { layoutAt = 0; wake(); },
    destroy() { dead = true; cancelAnimationFrame(raf); clean(); }
  };
}
