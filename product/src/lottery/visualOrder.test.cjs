"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");

// Exercise the production SSE handler, decode path and postMessage boundary.
// Only browser I/O and the clocks are synthetic.
const source = file => fs.readFileSync(path.join(__dirname, file), "utf8")
  .replace(/^import .*$/m, "").replace("export function", "function");
const settle = () => new Promise(resolve => setImmediate(resolve));
const role = { mode:"auto", personality:"lively", emotion:"neutral" };
const outfit = { prop_matsuri_fan:false, arm_L:true, prop_headband_ganbatte:true };
const text = "開獎喇！邊位咁好彩呢？";
const opening = {
  ...role, text, audioUrl:"/api/avatar/audio/synthetic.wav", expression:"surprised",
  phrase:"auto_open", motionPreset:"roof_open_hype", props:{ prop_matsuri_fan:true },
  segments:[{ lang:"yue", text, startMs:0, endMs:2400 }]
};
const wave = { expression:"amused", props:{prop_trophy:true}, replaceGesture:true,
  motionPreset:"greet_wave", keyframes:[{t:0},{t:1}], durationMs:1000 };

const timeOrigin = 1765000000123.25;
async function projection(runs = [[120,660],[920,2060]], isVideoQuiet, lease = {}, timed = false, originMs = timeOrigin) {
  const timers = new Map();
  let timer = 0;
  const posts = [], reports = [], callbacks = {}, sources = [], presences = [];
  let now = 0, seq = 0, uuid = 0, raf, release, panicEvents = 0;
  const gate = new Promise(done => { release = done; });
  const samples = new Float32Array((runs.at(-1)[1]+340)*16);
  for (const [from,to] of runs) samples.fill(.08, from*16, to*16);
  const buffer = { sampleRate:16000, length:samples.length, duration:samples.length/16000,
    numberOfChannels:1, getChannelData:()=>samples };
  const node = () => ({ connect:to=>to, disconnect(){}, gain:{ value:1, cancelScheduledValues(){}, setTargetAtTime(v){ this.value = v; } } });
  class AudioContext {
    state = "running";
    get currentTime() { return now/1000; }
    createGain = node;
    createAnalyser() { return {...node(), getFloatTimeDomainData:data=>data.fill(.1)}; }
    createDynamicsCompressor() {
      return {...node(), threshold:{}, knee:{}, ratio:{}, attack:{}, release:{}};
    }
    createBufferSource() {
      return {...node(), start() { sources.push(this); }, stop(){}};
    }
    async decodeAudioData() { return buffer; }
    async suspend() { this.state="suspended"; }
    async resume() { this.state="running"; }
  }
  const listen = (name,fn) => { callbacks[name] = fn; };
  const origin = "https://rig.invalid";
  const iframe = { addEventListener(){}, contentWindow:{ postMessage:m=>posts.push(structuredClone(m)) } };
  const context = {
    require: id => id === "./frameMeter.cjs" ? { frameMeter(){} } : require(id),
    window:{ addEventListener:listen }, document:{addEventListener(){}}, navigator:{},
    sessionStorage:{removeItem(){}}, location:{origin:"https://stage.invalid", href:"https://stage.invalid/"},
    crypto:{randomUUID:()=>String(++uuid)}, URL, URLSearchParams, AbortController, AbortSignal, AudioContext,
    performance:{ timeOrigin:originMs, now:()=>now, getEntriesByType:()=>[] },
    setInterval(){},
    setTimeout(fn, delay) {
      if (!timed) { fn(); return 0; }
      timers.set(++timer, { at:now+delay, fn });
      return timer;
    },
    clearTimeout(id) { timers.delete(id); },
    requestAnimationFrame:cb=>{ raf=cb; }, cancelAnimationFrame:()=>{ raf=null; },
    async fetch(url, options) {
      if (url instanceof URL) {
        if (url.pathname.startsWith("/api/sfx/")) {
          return {ok:true, async arrayBuffer(){ return new ArrayBuffer(16); }};
        }
        assert.equal(url.href, "https://stage.invalid"+opening.audioUrl);
        await gate;
        return {ok:true, async arrayBuffer(){ return new ArrayBuffer(0); }};
      }
      if (url === "/api/stage/mc") reports.push(JSON.parse(options.body));
      else {
        assert.equal(url,"/api/stage/presence");
        presences.push(JSON.parse(options.body));
      }
      const result = typeof lease === "function" ? lease(presences,callbacks) : lease;
      return { ok:true, json:()=>({primary:true, instanceId:"server", seq:0, leaseMs:5200, accepted:true, ...result}) };
    }
  };
  vm.runInNewContext(source("mcAudio.js")+"\n"+source("projection.js"), context);
  const stage = context.createProjection({
    iframe, phase:()=>"idle", onOwner(){}, onRig(){}, onRefresh(){}, onDismiss(){},
    isVideoQuiet,
    onPanic() { panicEvents++; }
  });
  stage.connect({addEventListener:listen});
  callbacks.connected();
  await settle();
  stage.sync({avatar:{enabled:true},director:role});
  stage.embed(origin+"/");
  let instance = "rig";
  const rig = (type, status, fields = {}) => callbacks.message({ source:iframe.contentWindow, origin, data:{
    ...fields, type, status, protocol:2, role:"stage_primary", characterId:"onigiri_mc",
    externalAudio:true, stageInstance:instance
  }});
  const restore = () => rig("AVATAR_STAGE_READY");
  restore();
  stage.unlock();
  const send = (type, fields) => callbacks.mc({data:JSON.stringify({
    type, ...fields, stageId:stage.stageId, instanceId:"server", seq:++seq
  })});
  return {
    stage, posts, reports, sources, presences,
    health(online) {
      stage.sync({avatar:{enabled:true,online},director:role});
      stage.embed(online ? origin+"/" : "");
      if (online) { instance += "-new"; restore(); }
    },
    panicEvents:()=>panicEvents, send, restore, disconnect:()=>callbacks.error(),
    async advance(ms) {
      now += ms;
      for (const [id, job] of [...timers]) {
        if (job.at <= now && timers.delete(id)) job.fn();
      }
      await settle();
    },
    rig,
    lose:()=>rig("AVATAR_STAGE_NOT_READY","context-lost"),
    step(ms) { now+=ms; raf?.(); },
    config: fields=>send("config",{config:{...role,...fields}}),
    play: fields=>send("play",{cueId:"call",...opening,...fields}),
    async release() { release(true); await settle(); },
    starts:()=>posts.filter(m=>m.type==="AVATAR_AUDIO_FRAME" && m.status==="started"),
    configs:()=>posts.filter(m=>m.type==="AVATAR_STAGE_CONFIG")
  };
}

const painted = { activeAppearance:"painted", appearanceStatus:"ready", paintedNameLead:true };
const firstName = { nameReading:true, phrase:null, motionPreset:"name_read", props:outfit };
const awardView = page => ({avatar:{enabled:true},director:role,stageMode:"award",award:{page}});
const leads = h => h.configs().filter(m => m.prepareName !== undefined);
async function timedProjection(ready = painted) {
  const h = await projection(undefined,undefined,{},true);
  h.rig("AVATAR_STAGE_READY",undefined,ready);
  return h;
}

test("only the authenticated live painted actor can request a name lead", async () => {
  for (const options of [
    {}, {...painted,paintedNameLead:"true"}, {...painted,paintedNameLead:false},
    {...painted,activeAppearance:"classic"}, {...painted,activeAppearance:"3d"},
    {...painted,appearanceStatus:"loading"}, {...painted,fallback:true}, {...painted,renderer:"3d"}
  ]) {
    const h = await timedProjection(options);
    h.play(firstName);
    assert.equal(h.configs().at(-1).holdForName,true);
    await h.release();
    assert.equal(h.sources.length,1);
    assert.equal(leads(h).length,0);
  }
  for (const exit of ["legacy","stale","false","other","silent","noRig","paused","loading"]) {
    const h = await timedProjection(exit==="legacy" ? {} : painted);
    const fields = {...firstName};
    if (exit==="legacy") h.rig("AVATAR_STAGE_STATUS","name-lead",{paintedNameLead:true});
    if (exit==="stale") {
      h.health(false);
      h.health(true);
      h.rig("AVATAR_STAGE_STATUS","name-lead",painted);
    }
    if (exit==="false") h.rig("AVATAR_STAGE_STATUS","name-lead",{paintedNameLead:false});
    if (exit==="other") fields.nameReading=false;
    if (exit==="silent") fields.silent=true;
    if (exit==="noRig") fields.noRig=true;
    if (exit==="paused") h.stage.post({type:"AVATAR_RENDER_PAUSE",paused:true});
    if (exit==="loading") h.rig("AVATAR_STAGE_BOUNDS",undefined,{...painted,appearanceStatus:"loading"});
    h.play(fields);
    await h.release();
    assert.equal(leads(h).length,0,exit);
    assert.equal(h.reports[0]?.event,"started",exit);
  }
});

test("withdraw for 370 ms once, then atomically hold through decoding and the nod between names", async () => {
  for (const report of ["ready","bounds","status","renderer"]) {
    const h = await timedProjection(report==="ready" ? painted : {...painted,paintedNameLead:false});
    if (report==="bounds") h.rig("AVATAR_STAGE_BOUNDS",undefined,painted);
    if (report==="status") h.rig("AVATAR_STAGE_STATUS","name-lead",{paintedNameLead:true});
    if (report==="renderer") h.rig("AVATAR_STAGE_STATUS","renderer-changed",painted);
    h.play(firstName);
    const preparation=h.configs().at(-1);
    assert.equal(preparation.prepareName,true,report);
    assert.deepEqual(Object.keys(preparation).sort(),["prepareName","prepareNameAt","seq","stageInstance","type"]);
    assert.equal(preparation.prepareNameAt,timeOrigin);
    h.rig("AVATAR_STAGE_STATUS","name-lead",{paintedNameLead:false});
    await h.advance(369);
    assert.equal(leads(h).length,1);
    assert.equal(h.reports.length,0);
    await h.advance(1);
    assert.equal(h.configs().at(-1).prepareName,false);
    assert.equal(h.configs().at(-1).holdForName,true);
    assert.equal(h.configs().at(-1).prepareNameAt,preparation.prepareNameAt);
    assert.equal(h.sources.length,0);
    await h.release();
    assert.equal(h.sources.length,1);
    assert.deepEqual(h.reports.map(m=>m.event),["started"]);
    await h.sources[0].onended();
    h.config({motionPreset:"name_nod",durationMs:430});
    h.rig("AVATAR_STAGE_BOUNDS",undefined,painted);
    await h.advance(420);
    h.play({...firstName,cueId:"next"});
    await settle();
    assert.equal(leads(h).length,2);
    assert.deepEqual(h.starts().map(m=>m.cueId),["call","next"]);
  }
});

test("the visual start belongs to one play through renderer loss, decoding and audio rejoin", async () => {
  const h=await timedProjection();
  await h.advance(53.5);
  h.play(firstName);
  const start=timeOrigin+53.5;
  assert.equal(h.configs().at(-1).prepareNameAt,start);
  await h.advance(24);
  h.lose();
  await settle();
  h.restore();
  assert.equal(h.configs().at(-1).holdForName,true);
  assert.equal(h.configs().at(-1).prepareNameAt,start);
  await h.release();
  assert.equal(h.sources.length,1); // loss releases the audio gate immediately
  const {seq,cueId}=h.starts().at(-1);
  h.rig("AVATAR_STAGE_STATUS","error",{detail:"audio-frame-timeout",seq,cueId});
  assert.equal(h.configs().at(-1).prepareNameAt,start);
  h.lose();
  h.restore();
  assert.equal(h.configs().at(-1).prepareNameAt,start);
  h.send("stop",{});
  h.lose();
  h.restore();
  assert.equal(h.configs().at(-1).prepareNameAt,undefined);
  h.play(firstName); // a new play can reuse the same cueId without a lead
  assert.equal(h.configs().at(-1).holdForName,true);
  assert.equal(h.configs().at(-1).prepareNameAt,undefined);
});

test("a missing or invalid cross-window origin leaves the existing lead and audio deadline intact", async () => {
  for (const origin of [null,0,-1,"123",Infinity,NaN]) {
    const h=await projection(undefined,undefined,{},true,origin);
    h.rig("AVATAR_STAGE_READY",undefined,painted);
    h.play(firstName);
    await h.release();
    assert.equal(h.configs().at(-1).prepareName,true);
    assert.equal(h.configs().at(-1).prepareNameAt,undefined);
    await h.advance(369);
    assert.equal(h.sources.length,0);
    await h.advance(1);
    assert.equal(h.sources.length,1);
    assert.equal(h.configs().at(-1).prepareNameAt,undefined);
  }
});

test("a painted inter-name nod bridges delivery jitter only until the next play", async () => {
  for (const [lead, gap, wanted] of [[true,433.3,false], [true,1499,false], [true,1500,true], [false,433.3,true]]) {
    const h=await timedProjection();
    h.play(firstName);
    await h.release();
    await h.advance(370);
    await h.sources[0].onended();
    h.config({motionPreset:"name_nod",durationMs:430,...(lead && {nameContinues:true})});
    assert.equal(h.configs().at(-1).nameContinues,lead?true:undefined);
    h.rig("AVATAR_STAGE_BOUNDS",undefined,painted);
    await h.advance(gap);
    h.play({...firstName,cueId:"second"});
    await settle();
    assert.equal(leads(h).length,wanted?3:2);
    assert.equal(h.starts().length,wanted?1:2);
  }
});

test("a missing end acknowledgement, legacy renderer or refreshed rig cannot rearm a name", async () => {
  for (const reason of ["legacy","no-end","rejoin"]) {
    const h=await timedProjection(reason==="legacy"?{}:painted);
    if (reason!=="no-end") {
      h.play(firstName);
      await h.release();
      await h.advance(370);
      await h.sources[0].onended();
    }
    h.config({motionPreset:"name_nod",durationMs:430,nameContinues:true});
    assert.equal(h.configs().at(-1).nameContinues,reason==="rejoin"?true:undefined);
    const count=h.configs().length;
    h.restore();
    assert.ok(h.configs().slice(count).every(c=>c.nameContinues===undefined && !c.holdForName));
  }
});

test("a painted withdrawal and the existing award-page wait share the original deadline", async () => {
  for (const pageAt of [0,135,370,613,2499,2500]) {
    const h=await timedProjection();
    await h.release();
    h.stage.sync(awardView(pageAt===0 ? 2 : 1));
    h.play({...firstName,page:2});
    if (pageAt>370) {
      await h.advance(370);
      assert.equal(h.configs().at(-1).holdForName,true);
      assert.equal(h.sources.length,0);
    }
    await h.advance(pageAt>370 ? pageAt-370 : pageAt);
    h.stage.sync(awardView(2));
    await settle();
    if (pageAt<370) {
      assert.equal(h.sources.length,0);
      await h.advance(370-pageAt);
    }
    if (pageAt===2500) {
      assert.equal(h.configs().at(-1).holdForName,false);
      assert.equal(h.sources.length,0);
      assert.deepEqual(h.reports.map(m=>m.event),["failed"]);
    } else {
      assert.equal(h.sources.length,1,String(pageAt));
      assert.deepEqual(h.reports.map(m=>m.event),["started"]);
    }
  }
});

test("stop, emergency, lease loss, hidden mode or replacement cancel without waiting for the clock", async () => {
  for (const [exit,cancel] of Object.entries({
    stop:h=>h.send("stop",{}), panic:h=>h.send("stop",{panic:true,showSeq:1}), local:h=>h.stage.panic(),
    lease:h=>h.send("revoke",{}), disconnect:h=>h.disconnect(), destroy:h=>h.stage.destroy(),
    video:h=>h.stage.sync({...awardView(1),video:{active:true}}),
    hide:h=>h.stage.sync({avatar:{enabled:true,slotOverride:"hidden"},director:role}),
    human:h=>h.stage.sync({avatar:{enabled:true},director:{mode:"human"}}),
    noRig:h=>h.config({noRig:true}), replace:h=>h.play({cueId:"other"})
  })) {
    const h=await timedProjection();
    await h.release();
    h.play(firstName);
    await h.advance(14);
    cancel(h);
    assert.deepEqual(leads(h).map(m=>m.prepareName),[true,false],exit);
    await h.advance(2600);
    assert.deepEqual(h.starts().map(m=>m.cueId),exit==="replace" ? ["other"] : [],exit);
    assert.ok(!h.reports.some(r=>r.cueId==="call" && ["started","ended"].includes(r.event)),exit);
  }
});

test("renderer fallback proceeds immediately, audio errors release the hold and a stale timer cannot replay", async () => {
  for (const exit of ["lost","switch","health","pause","failed"]) {
    const h=await timedProjection();
    await h.release();
    h.play({...firstName,...(exit==="failed" && {audioUrl:"https://wrong.invalid/name.wav"})});
    await h.advance(29);
    if (exit==="lost") h.lose();
    if (exit==="health") h.health(false);
    if (exit==="switch") h.rig("AVATAR_STAGE_STATUS","renderer-changed",
      {activeAppearance:"classic",appearanceStatus:"fallback",paintedNameLead:false});
    if (exit==="pause") h.stage.post({type:"AVATAR_RENDER_PAUSE",paused:true});
    if (exit==="failed") await h.advance(341);
    await settle();
    assert.equal(leads(h).at(-1).prepareName,false,exit);
    if (exit==="failed") {
      assert.equal(h.configs().at(-1).holdForName,false);
      assert.deepEqual(h.reports.map(m=>m.event),["failed"]);
    } else {
      assert.equal(h.sources.length,1,exit);
      if (exit==="lost") h.restore();
      if (exit==="health") h.health(true);
      await h.advance(600);
      assert.equal(h.sources.length,1,exit);
    }
  }
});

test("late messages, old callbacks and the handoff microtask cannot start a cancelled name", async () => {
  for (const phase of ["preparation","handoff","decoding","late","expired"]) {
    const h=await timedProjection();
    h.play(firstName);
    if (phase==="preparation") {
      await h.advance(68);
      h.send("stop",{});
      h.rig("AVATAR_STAGE_BOUNDS",undefined,painted);
      h.play({...firstName,cueId:"new"});
      await h.advance(302);
      assert.equal(leads(h).at(-1).prepareName,true);
      await h.advance(68);
    } else if (phase==="handoff") {
      const tick=h.advance(370);
      h.send("stop",{panic:true,showSeq:5});
      await tick;
    } else if (phase==="decoding") {
      await h.advance(370);
      h.send("stop",{});
    } else if (phase==="late") {
      await h.advance(300);
      h.health(false);
      h.health(true);
      h.send("stop",{});
      h.rig("AVATAR_STAGE_STATUS","name-lead",painted);
      h.play({...firstName,cueId:"new"});
      assert.equal(h.configs().at(-1).holdForName,true);
    } else await h.advance(5300);
    await h.release();
    await h.advance(600);
    assert.deepEqual(h.starts().map(m=>m.cueId),["preparation","late"].includes(phase)?["new"]:[],phase);
    assert.equal(leads(h).at(-1).prepareName,false,phase);
  }
});

test("a wrist edit mask reaches the active frame once but is never replayed as a durable choice", async () => {
  const ids=["arm_L_thumbsup","arm_R_idle"];
  const props={arm_L_thumbsup:true,arm_R_idle:true};
  for (const handMask of [0,1,2,3]) {
    const h=await projection();
    h.config({replaceGesture:true, wardrobeOnly:true, props,
      poseIntent:{source:"operator",ids,handMask}});
    assert.equal(h.configs().at(-1).poseIntent.handMask,handMask);
    h.lose();
    h.restore();
    const restored=h.configs().at(-1);
    assert.equal("handMask" in restored.poseIntent,false);
    assert.deepEqual([...restored.poseIntent.ids],ids);
    h.health(false);
    h.health(true);
    assert.equal("handMask" in h.configs().at(-1).poseIntent,false);
  }
  const grant=await projection(undefined,undefined,{leaseId:23,operatorPose:{
    props, poseIntent:{source:"operator",ids,handMask:2},
    playbackRevision:"session",seq:0,instanceId:"server",leaseId:23
  }});
  assert.equal("handMask" in grant.configs().at(-1).poseIntent,false);
});

test("only a fresh lease can return the operator wardrobe, never an old cue or camera request", async () => {
  const operatorPose = { props: wave.props, poseIntent: { source:"operator", ids:["prop_trophy"] },
    playbackRevision:"session", seq:0, instanceId:"server", leaseId:23,
    keyframes:wave.keyframes, motionPreset:"never", startCamera:true };
  for (const stale of [null, {leaseId:22}, {instanceId:"stale"}, {seq:99},
    {poseIntent:{source:"cue", ids:["prop_trophy"]}}]) {
    const h = await projection(undefined, undefined, { leaseId:23, operatorPose:{ ...operatorPose, ...stale } });
    assert.ok(h.presences[0].poseSnapshot);
    const restored = h.configs().at(-1);
    assert.equal(!!restored.props?.prop_trophy, !stale);
    assert.equal(!!restored.poseIntent, !stale);
    assert.ok(!restored.motionPreset && !restored.keyframes && !restored.startCamera);
  }
});

test("a Studio health outage on the same lease keeps only the latest static operator choice", async () => {
  for (const duringOutage of ["unchanged","replace","clear","stop","noRig"]) {
    const h = await projection(undefined, undefined, { leaseId:23 });
    const intent = {source:"operator",ids:["prop_trophy"]};
    h.config({...wave,poseIntent:intent,startCamera:true});
    h.health(false);
    const next = duringOutage === "replace" ? ["prop_party_shades"] : [];
    if (duringOutage === "replace" || duringOutage === "clear") {
      h.config({replaceGesture:true,props:{prop_party_shades:!!next.length},poseIntent:{source:"operator",ids:next}});
    } else if (duringOutage === "stop") h.send("stop",{});
    else if (duringOutage === "noRig") h.config({noRig:true});
    h.health(true);
    const restored = h.configs().at(-1);
    assert.equal(restored.stageInstance,"rig-new");
    assert.deepEqual(restored.poseIntent?.ids, duringOutage === "unchanged" ? intent.ids :
      ["clear","replace"].includes(duringOutage) ? next : undefined, duringOutage);
    assert.equal(!!restored.props?.prop_trophy, duringOutage === "unchanged");
    assert.ok(!restored.keyframes && !restored.motionPreset && !restored.startCamera);
    assert.equal(h.starts().length,0);
  }
});

test("a wardrobe change ahead of the first grant discards the stale snapshot and rechecks after acquiring", async () => {
  for (const removed of [false, true]) {
    const h = await projection(undefined, undefined, (presences, callbacks) => {
      const first = presences.length === 1;
      const request = presences.at(-1);
      if (first) callbacks.mc({data:JSON.stringify({stageId:request.stageId,instanceId:"server",seq:1,
        type: removed ? "stop" : "config",config:{...wave,startCamera:true}})});
      const seq = first ? 0 : 1;
      const id = first ? "prop_trophy" : "prop_party_shades";
      const operatorPose = request.poseSnapshot && (first || !removed) ? {
        props:{[id]:true},poseIntent:{source:"operator",ids:[id]},seq,leaseId:23,
        playbackRevision:"session",instanceId:"server",startCamera:true,motionPreset:"greet_wave"
      } : undefined;
      return {leaseId:23,seq,operatorPose};
    });
    await settle();
    assert.ok(h.presences[1]?.poseSnapshot);
    assert.ok(h.configs().every(m=>!m.props?.prop_trophy && !m.startCamera && !m.motionPreset));
    assert.equal(!!h.configs().at(-1).props?.prop_party_shades,!removed);
    assert.equal(h.starts().length,0);
  }
});

test("a cue and appearance edits preserve explicit hands across restoration without replay", async () => {
  const h = await projection();
  const intent = { source:"operator", ids:["prop_trophy"] };
  h.config({ ...wave, poseIntent:intent });
  h.play({ poseIntent:{ source:"cue", ids:["prop_matsuri_fan"] } });
  await h.release();
  assert.equal(h.starts()[0].poseIntent.source,"cue");
  assert.ok(h.starts()[0].props.prop_matsuri_fan);
  h.config({expression:"happy",leftEye:"heart"});
  h.lose();
  h.restore();
  const restored = h.configs().at(-1);
  assert.deepEqual(restored.props,wave.props);
  assert.deepEqual(restored.poseIntent,intent);
  assert.ok(!restored.keyframes && !restored.motionPreset && !restored.startCamera);
  h.step(100);
  assert.ok(h.starts().at(-1).rejoin);
  assert.equal(h.starts().at(-1).poseIntent,undefined);
  h.send("stop",{keepWardrobe:true});
  assert.equal(h.posts.at(-1).keepWardrobe,true);
  h.lose();
  h.restore();
  assert.deepEqual(h.configs().at(-1).poseIntent,intent);
  h.send("stop",{});
  h.lose();
  h.restore();
  assert.equal(h.configs().at(-1).poseIntent, undefined);
});

test("a pending name holds the hands through decode and restoration, without a false audio start", async () => {
  const h = await projection();
  h.play({ nameReading: true, phrase: null, props: outfit });
  assert.equal(h.configs().at(-1).holdForName, true);
  assert.equal(h.starts().length, 0);
  assert.equal(h.reports.length, 0);
  h.lose();
  const latest = { source: "operator", ids: ["prop_golden_onigiri"] };
  h.config({ wardrobeOnly: true, poseIntent: latest, props: { prop_golden_onigiri: true } });
  h.restore();
  assert.equal(h.configs().at(-1).holdForName, true);
  assert.deepEqual(h.configs().at(-1).poseIntent, latest);
  assert.equal(h.starts().length, 0);
  await h.release();
  assert.equal(h.starts().length, 1);
  assert.equal(h.starts()[0].nameReading, true);
  assert.equal(h.starts()[0].rejoin, undefined);
});

test("interrupting a loading name releases protection without reviving the old cue", async () => {
  const h = await projection();
  h.play({ nameReading: true, phrase: null, props: outfit });
  h.play({ cueId: "other" });
  assert.equal(h.configs().at(-1).holdForName, false);
  await h.release();
  assert.deepEqual(h.starts().map(m=>m.cueId),["other"]);
  assert.deepEqual(h.reports.map(m=>m.event),["started"]);
});

test("an interrupted visual sample keeps the active name quiet until the next real sample or terminal event", async () => {
  for (const exit of ["resume","end","replace","cancel","ordinary"]) {
    const h=await projection();
    h.play({nameReading:exit!=="ordinary",phrase:null,props:outfit});
    await h.release();
    h.step(200);
    const {seq,cueId}=h.starts()[0];
    const stall=(fields={})=>h.rig("AVATAR_STAGE_STATUS","error",
      {detail:"audio-frame-timeout",seq,cueId,...fields});
    const mark=h.configs().length;
    stall({seq:seq-1});
    stall({cueId:"old"});
    stall({detail:"unrelated"});
    assert.equal(h.configs().length,mark);
    stall();
    stall();
    if (exit==="ordinary") {
      assert.equal(h.configs().length,mark);
    } else {
      assert.equal(h.configs().length,mark+1);
      assert.equal(h.configs().at(-1).holdForName,true);
      assert.ok(!h.configs().at(-1).startCamera&&!h.configs().at(-1).props);
    }
    if (exit==="end") {
      h.sources[0].onended();
      await settle();
      assert.equal(h.configs().at(-1).holdForName,false);
      assert.deepEqual(h.reports.map(m=>m.event),["started","ended"]);
    } else if (exit==="cancel") {
      h.send("stop",{});
      h.step(10);
      assert.ok(h.posts.some(m=>m.type==="AVATAR_STAGE_STOP"));
      assert.equal(h.starts().length,1);
    } else if (exit==="replace") {
      h.play({cueId:"new",nameReading:true,phrase:null});
      assert.equal(h.configs().at(-1).holdForName,true);
      await settle();
      assert.deepEqual(h.starts().map(m=>m.cueId),["call","new"]);
    } else {
      h.step(1600);
      assert.equal(h.starts().at(-1).rejoin,true);
      assert.equal(h.starts().at(-1).nameReading,exit!=="ordinary");
      stall();
      assert.equal(h.configs().length,mark+Number(exit!=="ordinary"));
      assert.deepEqual(h.reports.map(m=>m.event),["started"]);
      assert.equal(h.sources.length,1);
    }
  }
});

test("name recovery keeps the same operator snapshot and uses the newest explicit clear", async () => {
  const h = await projection();
  h.config({...wave,poseIntent:{source:"operator",ids:["prop_trophy"]}});
  h.play({nameReading:true,phrase:null,props:{arm_L:true,arm_R:true},
    poseIntent:{source:"cue",ids:[]},motionPreset:"name_read"});
  await h.release();
  h.lose();
  h.config({wardrobeOnly:true,replaceGesture:true,props:{arm_L:true,arm_R:true,prop_trophy:false},
    poseIntent:{source:"operator",ids:[]}});
  h.restore();
  const back = h.configs().at(-1);
  assert.ok(back.holdForName);
  assert.deepEqual(back.poseIntent,{source:"operator",ids:[]});
  assert.equal(back.props.prop_trophy,false);
  h.sources[0].onended();
  await settle();
  assert.equal(h.configs().at(-1).holdForName,false);
});

test("legacy static patches survive intervening cues without making transient choices sticky", async () => {
  const h = await projection();
  h.config({replaceGesture:true,props:outfit});
  h.play();
  await h.release();
  h.config(wave);
  h.lose();
  h.restore();
  assert.deepEqual(h.configs().at(-1).props,outfit);
  assert.equal(h.configs().at(-1).poseIntent,undefined);
});

test("a later emotion survives loading without losing decoded gestures or mouth marks", async () => {
  const h = await projection();
  h.play();
  await settle();
  h.config({emotion:"tense",expression:"focused"});
  await h.release();
  const [start] = h.starts();
  assert.equal(h.configs().at(-1).emotion, "tense");
  assert.ok(!("emotion" in start) && !("expression" in start));
  assert.equal(start.motionPreset,"roof_open_hype");
  assert.ok(start.keyframes.length > 3 && start.segments[0].visemes.length > 3);
  h.sources[0].onended();
  await settle();
  assert.deepEqual(h.reports.map(r=>r.event),["started","ended"]);
  assert.equal(h.sources.length,1);
});

test("changing the face while loading a redraw also suppresses its temporary sweat and question", async () => {
  const h = await projection([[80,360],[860,3000],[3380,5460],[6000,6900]]);
  h.play({ phrase:null, card:"void_redraw", motionPreset:"void_shrug", props:{prop_void_sweat:true} });
  h.config({emotion:"happy",expression:"happy"});
  await h.release();
  const [start] = h.starts();
  assert.equal(start.question,undefined);
  assert.equal(start.props.prop_void_sweat,false);
  assert.ok(start.keyframes.length > 3);
});

test("a newer manual gesture runs once while speech prepares, then only its mouth joins", async () => {
  const h = await projection();
  h.play();
  await settle();
  h.config(wave);
  h.config({emotion:"touched",expression:"cry"});
  await h.release();
  const [start] = h.starts();
  assert.equal(start.rejoin,true);
  assert.ok(!("props" in start) && !("emotion" in start) && !("keyframes" in start));
  assert.equal(h.configs().filter(m=>m.motionPreset==="greet_wave").length,1);
  assert.equal(h.configs().at(-1).emotion,"touched");
  assert.ok(start.segments[0].visemes.length > 3);
  h.step(240);
  assert.equal(h.posts.at(-1).status,"playing");
  assert.ok(h.posts.at(-1).level > 0);
  assert.deepEqual(h.reports.map(r=>r.event),["started"]);
  assert.equal(h.sources.length,1);
});

test("a lost renderer never queues a nod, wink, wave or temporary prop for the next name", async () => {
  const h = await projection();
  h.play({nameReading:true,expression:"focused",phrase:null,motionPreset:"name_read",
    props:{arm_L:true},segments:[{lang:"yue",text:"",startMs:0,endMs:2400}]});
  h.config({mode:"face",emotion:"excited",expression:"surprised"});
  await h.release();
  const [name] = h.starts();
  assert.ok(name.nameReading && !name.rejoin && name.expression==="focused");
  assert.equal(name.segments[0].text,"");
  h.lose();
  h.sources[0].onended();
  await settle();
  h.config({expression:"happy",motionPreset:"name_nod",keyframes:[{t:.43}],durationMs:430});
  h.play({cueId:"next", nameReading:true, phrase:null, props:outfit});
  await settle();
  h.step(1400);
  h.restore();
  const restored = h.configs().at(-1);
  assert.equal(restored.motionPreset,undefined);
  assert.equal(restored.expression,undefined);
  assert.deepEqual(restored.props,outfit);
  h.step(90);
  h.lose();
  h.config({...wave,personality:"formal",emotion:"playful"});
  h.step(1600);
  h.restore();
  const retry = h.configs().at(-1);
  assert.equal(retry.emotion,"playful");
  assert.equal(retry.personality,"formal");
  assert.ok(!retry.motionPreset && !retry.keyframes && !retry.durationMs && !retry.replaceGesture);
  assert.ok(!retry.expression && !retry.props?.prop_trophy && !retry.startCamera);
  h.step(90);
  assert.deepEqual(h.starts().map(m=>[m.cueId,!!m.rejoin,m.timeMs]),
    [["call",false,0],["next",true,1490],["next",true,3180]]);
  assert.deepEqual(h.reports.map(r=>r.event),["started","ended","started"]);
  assert.equal(h.sources.length,2);
});

test("a static choice survives recovery and a stop cancels pending visual and sound", async () => {
  const h = await projection();
  h.play();
  await settle();
  h.lose();
  h.config({replaceGesture:true,props:{prop_trophy:true},expression:"happy"});
  h.restore();
  assert.deepEqual(h.configs().at(-1).props,{prop_trophy:true});
  h.send("stop",{});
  await h.release();
  h.lose();
  h.restore();
  h.step(50);
  assert.equal(h.configs().at(-1).props,undefined);
  assert.deepEqual(h.reports,[]);
  assert.deepEqual(h.starts(),[]);
});

test("zero-PII name cues blank top-level text at Studio iframe boundary while forwarding canonical visemes", async () => {
  const h = await projection();
  const visemes = [{ startMs: 0, endMs: 180, viseme: "A" }, { startMs: 180, endMs: 360, viseme: "REST" }];
  h.play({
    nameReading: true,
    text: "恭喜 陳大文",
    expression: "focused",
    phrase: null,
    motionPreset: "name_read",
    props: { arm_L: true },
    segments: [{ lang: "yue", text: "陳大文", startMs: 0, endMs: 400, visemes, secret: "leak" }]
  });
  await h.release();
  const [name] = h.starts();
  assert.equal(name.nameReading, true);
  assert.equal(name.text, "");
  assert.equal(name.segments.length, 1);
  assert.equal(name.segments[0].text, "");
  assert.deepEqual(name.segments[0].visemes, visemes);
  assert.equal("secret" in name.segments[0], false);
});

test("panic stop kills active SFX via panicCut and reports muted, while routine stop preserves SFX", async () => {
  const h = await projection();
  const played = await h.stage.playSfx("roof_open");
  assert.equal(played.ok, true);
  assert.equal(h.stage.sfxState().activeCount, 1);

  // Routine non-panic stop keeps SFX playing
  h.send("stop", { panic: false });
  assert.equal(h.stage.sfxState().activeCount, 1);
  assert.equal(h.panicEvents(), 0);

  // Panic stop cuts SFX unconditionally and confirms muted
  h.send("stop", { panic: true });
  await settle();
  assert.equal(h.stage.sfxState().activeCount, 0);
  assert.equal(h.panicEvents(), 1);
  assert.equal(h.reports.at(-1).event, "muted");
});

test("operator set-sfx, and Studio delegate telemetry propagate through projection", async () => {
  const h = await projection();
  h.send("operator", { action: "set-sfx", sfxMuted: true, sfxVolume: 0.4 });
  await settle();
  assert.equal(h.stage.sfxState().muted, true);
  assert.equal(h.stage.sfxState().volume, 0.4);

  h.rig("AVATAR_STAGE_STATUS", "tracking");
  // Emit a tracking payload carrying per-detector GPU/CPU delegates
  h.stage.sync({ avatar: { enabled: true }, director: { ...role, sfxMuted: false, sfxVolume: 0.6 } });
  assert.equal(h.stage.sfxState().muted, false);
  assert.equal(h.stage.sfxState().volume, 0.6);
});

test("panic reports mute-failed if the video is audible even after Web Audio goes quiet", async () => {
  let audible = true;
  const h = await projection(undefined, () => !audible);
  h.send("stop", { panic: true });
  assert.equal(h.panicEvents(), 1);
  assert.equal(h.reports.at(-1).event, "mute-failed");
  audible = false;
  h.send("stop", { panic: true });
  assert.equal(h.reports.at(-1).event, "muted");
});

test("local panic rejects playing snapshots during the POST and after a failed POST", async () => {
  const h = await projection();
  const playing = { showSeq: 12, avatar: { enabled: true }, video: { active: true, status: "playing" } };
  let reject;
  const pending = h.stage.panic(() => new Promise((_, fail) => { reject = fail; }));
  assert.equal(h.stage.sync(playing), false);
  reject(new Error("offline"));
  await pending;
  assert.equal(h.stage.sync({ ...playing, showSeq: 14 }), false);
  h.play();
  await h.release();
  assert.equal(h.sources.length, 0);
  assert.equal((await h.stage.playSfx("roof_open")).ok, false);
  h.stage.sync({ showSeq: 15, avatar: { enabled: false } });
  h.stage.sync({ showSeq: 16, avatar: { enabled: true } });
  assert.equal(h.stage.panicked(), false);
});

test("SSE panic rejects late award or draw state until a strictly newer restore", async () => {
  const h = await projection();
  const playing = { avatar: { enabled: true }, director: { panicked: false },
    video: { active: true, status: "playing" } };
  h.stage.sync({ ...playing, showSeq: 20 });
  h.send("stop", { panic: true, showSeq: 22 });
  assert.equal(h.reports.at(-1).event, "muted"); // Video callback is optional.
  h.stage.sync({ showSeq: 19, avatar: { enabled: false } }); // Older stop cannot lower the watermark.
  for (const showSeq of [21, 22]) {
    assert.equal(h.stage.sync({ ...playing, showSeq }), false);
    assert.equal(h.stage.panicked(), true);
  }
  h.stage.sync({ ...playing, showSeq: 23, director: { panicked: true } });
  assert.equal(h.stage.panicked(), true);
  h.stage.sync({ ...playing, showSeq: 24, video: { active: true, status: "paused" } });
  assert.equal(h.stage.panicked(), false);
  assert.equal((await h.stage.playSfx("roof_open")).ok, true);
});

test("a rapid restore waits for the local panic POST even after the stop event", async () => {
  const h = await projection();
  let finish;
  const pending = h.stage.panic(() => new Promise(resolve => { finish = resolve; }));
  h.send("stop", { panic: true, showSeq: 50 });
  const restored = { showSeq: 51, avatar: { enabled: true }, director: { panicked: false } };
  assert.equal(h.stage.sync(restored), false);
  assert.equal(h.stage.panicked(), true);
  finish({ ok: true, state: { showSeq: 50, avatar: { enabled: false } } });
  await pending;
  h.stage.sync(restored);
  assert.equal(h.stage.panicked(), false);
});

test("mapping-only config leaves pending speech face and pose ordering unchanged", async () => {
  const h = await projection();
  h.play();
  await settle();
  h.config({ mappingOnly: true, autoGestureSwap: false, micLocked: true,
    startCamera: true, expression: "cry", props: outfit, replaceGesture: true });
  const sent = h.configs().at(-1);
  assert.deepEqual(sent, { type: "AVATAR_STAGE_CONFIG", seq: sent.seq, stageInstance: "rig",
    mode: "auto", autoGestureSwap: false, micLocked: true });
  await h.release();
  const [start] = h.starts();
  assert.equal(start.expression, opening.expression);
  assert.equal(start.motionPreset, opening.motionPreset);
});

test("READY restores independent facial channels, static pose and live mapping preferences", async () => {
  const h = await projection();
  const face = { expression: "sleepy", leftEye: "heart", rightEye: "closed", mouth: "inherit" };
  h.config({ expression: "happy", props: outfit, replaceGesture: true });
  h.config(face);
  const sent = h.configs().at(-1);
  for (const key of ["props", "keyframes", "replaceGesture"]) assert.ok(!(key in sent));
  h.lose();
  h.config({ mappingOnly: true, autoGestureSwap: false, micLocked: true, emotion: "tense" });
  h.restore();
  const ready = h.configs().at(-1);
  assert.deepEqual(ready.props, outfit);
  assert.equal(ready.emotion, role.emotion);
  assert.equal(ready.autoGestureSwap, false);
  assert.equal(ready.micLocked, true);
  for (const [key, value] of Object.entries(face)) assert.equal(ready[key], value);
  assert.ok(!ready.startCamera);
});

test("READY uses a fresh stage snapshot without a queued camera request", async () => {
  const h = await projection();
  h.lose();
  h.stage.sync({ avatar: { enabled: true, leftEye: "normal", mouth: "yawn" },
    director: { ...role, mode: "upper", autoGestureSwap: false, micLocked: true } });
  h.restore();
  const ready = h.configs().at(-1);
  assert.equal(ready.leftEye, "normal");
  assert.equal(ready.rightEye, "inherit");
  assert.equal(ready.mouth, "yawn");
  assert.equal(ready.autoGestureSwap, false);
  assert.equal(ready.micLocked, true);
  assert.ok(!ready.startCamera);
});
