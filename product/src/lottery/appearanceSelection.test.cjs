"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const base = "http://127.0.0.1:15831/?mode=pet&stage=1&character=onigiri_mc";
const painted = { version: 1, renderer: "2d", appearance: "painted" };
const classic = { version: 2, renderer: "2d" };
const volume = { version: 3, renderer: "3d" };
function fixture(search = "") {
  const sent = [];
  let frame;
  const src = fs.readFileSync(path.join(__dirname, "stagePlacement.js"), "utf8").replace("export function", "function");
  const sandbox = vm.createContext({ require, URL, URLSearchParams, location: {search, href:base}, innerWidth:1920,
    innerHeight:1080, document:{querySelectorAll:()=>[]},
    performance, requestAnimationFrame: fn => {frame = fn;return 1;},cancelAnimationFrame(){} });
  vm.runInContext(src,sandbox);
  const hidden = {classList:{contains:()=>true}};
  const stage = sandbox.createStagePlacement({ avatarStageSlot: {dataset:{},style:{removeProperty(){}}},
    videoStage:hidden, toast:hidden, workerLine:{children:[]} }, m => sent.push(m),()=>{},()=>{});
  return { stage, sent, paint() { const next=frame;frame=null;next?.(100); },
    sync(staging,ready=true) {stage.sync({serverEpoch:7,director:{mode:"manual",staging}}, {}, ready, ready, "shop");} };
}

test("a warm 3D retry cannot report the previous fallback between renderer confirmation and layout", () => {
  const {stage,sync,paint}=fixture();
  const status={type:"AVATAR_STAGE_STATUS",status:"renderer-changed",requestedAppearance:"3d"};
  const failed={...status,renderer:"2d",activeAppearance:"classic",appearanceStatus:"fallback",
    fallback:true,fallbackReason:"volume"};
  const ready={...status,renderer:"3d",activeAppearance:"3d",appearanceStatus:"ready",fallback:false};
  sync(volume);
  stage.bounds(failed);
  paint();
  assert.equal(stage.stats().movement,"fallback");
  stage.bounds(ready);
  // A presence heartbeat can run before the scheduled animation frame.
  assert.equal(stage.stats().activeAppearance,"3d");
  assert.equal(stage.stats().appearanceStatus,"ready");
  assert.equal(stage.stats().movement,"waiting");
  stage.bounds({type:"AVATAR_STAGE_BOUNDS",renderer:"3d",feet:[.5,.9],box:[.15,.12,.85,.95]});
  paint();
  assert.equal(stage.stats().movement,"ready");
  stage.bounds(ready);
  assert.equal(stage.stats().movement,"ready");
  stage.bounds(failed);
  assert.equal(stage.stats().movement,"fallback");
  assert.equal(stage.stats().fallbackReason,"volume");
  paint();
  assert.equal(stage.stats().movement,"fallback");
  stage.bounds({...failed,appearanceStatus:"loading",fallback:false});
  assert.equal(stage.stats().movement,"waiting");
});

test("a live appearance switch leaves the current iframe untouched, remount uses the current preference", () => {
  for (const search of ["", "?appearance=painted", "?renderer=invalid&appearance=painted", "?renderer=2d&appearance=bad"]) {
    assert.equal(fixture(search).stage.url(base),base);
  }
  const {stage, sync, sent, paint} = fixture("?renderer=2d&appearance=painted");
  const mount = stage.url(base);
  assert.equal(new URL(mount).searchParams.get("appearance"), "painted");
  assert.equal(new URL(mount).searchParams.get("renderer"), "2d");
  sync(painted);
  stage.bounds({type:"AVATAR_STAGE_READY",renderer:"2d",requestedAppearance:"painted",activeAppearance:"classic",appearanceStatus:"loading"});
  paint();
  assert.equal(sent[0].avatar3d.appearance,"painted");
  assert.equal(stage.stats().appearanceStatus,"loading");
  stage.bounds({type:"AVATAR_STAGE_STATUS",renderer:"2d",requestedAppearance:"painted",activeAppearance:"painted",appearanceVersion:"2.6.0",appearanceStatus:"ready"});
  stage.bounds({type:"AVATAR_STAGE_BOUNDS",renderer:"2d"});
  paint();
  assert.equal(sent.length,1);
  assert.equal(stage.stats().activeAppearance,"painted");
  assert.equal(stage.stats().appearanceVersion,"2.6.0");
  for (const reason of ["no-hat", "hands-busy", "hand-transition", "unsupported", ""]) {
    stage.bounds({type:"AVATAR_STAGE_BOUNDS",renderer:"2d",hatBlockReason:reason});
    assert.equal(stage.stats().hatBlockReason,reason && reason !== "unsupported" ? reason : undefined);
  }
  stage.command({staging:classic,reset:true});
  stage.command({staging:painted,reset:true});
  paint();
  assert.equal(sent.at(-1).avatar3d.appearance,undefined);
  assert.equal(stage.url(base,classic),mount);
  stage.url("");
  assert.equal(stage.url(base,classic),base);
  sync(classic,false);
  assert.equal(stage.stats().activeAppearance,undefined);
  stage.url("");
  assert.equal(new URL(stage.url(base,volume)).searchParams.get("renderer"),"3d");
  assert.equal(new URL(stage.url(base,volume)).searchParams.has("appearance"),false);
});

test("a legacy stage, a failed load and a later retry do not report a false painted success", () => {
  const {stage,sync,paint} = fixture();
  sync(painted);
  stage.bounds({type:"AVATAR_STAGE_READY",renderer:"2d"});
  paint();
  assert.equal(stage.stats().fallbackReason,"unsupported");
  assert.equal(stage.stats().activeAppearance,"classic");
  const status={type:"AVATAR_STAGE_STATUS",renderer:"2d",requestedAppearance:"painted",activeAppearance:"classic"};
  stage.bounds({...status,appearanceStatus:"fallback",fallbackReason:"missing"});
  assert.equal(stage.stats().fallbackReason,"missing");
  stage.bounds({...status,appearanceStatus:"fallback",fallbackReason:"C:/private"});
  assert.ok(!JSON.stringify(stage.stats()).includes("private"));
  stage.bounds({...status,appearanceStatus:"loading"});
  assert.equal(stage.stats().fallbackReason,undefined);
  stage.bounds({...status,activeAppearance:"painted",appearanceStatus:"ready",appearanceVersion:"untrusted"});
  assert.notEqual(stage.stats().activeAppearance,"painted");
});
