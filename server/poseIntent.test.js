"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { buildPoseSelection, buildAvatarPartsPatch, editPoseSelection, ALL_AVATAR_PROPS, ALL_POSE_PARTS } = require("./avatarBridge");

const red = "prop_glowstick_R", yellow = "prop_glowstick_L", bowl = "prop_feast_bowl_plain";
const trophy = "prop_trophy", fan = "prop_matsuri_fan", heart = "arm_both_heart";
function check(choices) {
  const { props, poseIntent } = buildPoseSelection(choices);
  assert.equal(Object.keys(props).length, ALL_AVATAR_PROPS.length + ALL_POSE_PARTS.length);
  assert.deepEqual(buildAvatarPartsPatch(poseIntent.ids), props);
  for (const id of poseIntent.ids) assert.equal(props[id], true, id);
  const occupied = new Set();
  const held = ALL_AVATAR_PROPS.filter(id => props[id] && !["prop_floating_hearts_notes",
    "prop_headband_ganbatte", "prop_void_sweat", "prop_party_shades"].includes(id));
  for (const id of held) {
    for (const side of id === bowl ? ["L", "R"] : id === red ? ["R"] : ["L"]) {
      assert.equal(occupied.has(side), false, "Duplicate " + side + " " + JSON.stringify(choices));
      occupied.add(side);
    }
    const match = buildAvatarPartsPatch([id]);
    for (const arm of ALL_POSE_PARTS) {
      if (match[arm] && (arm.startsWith("arm_L") && id !== red ||
          arm.startsWith("arm_R") && (id === bowl || id === red))) assert.ok(props[arm]);
    }
  }
  return { props, poseIntent };
}

test("explicit hands and default fill keep different intent with byte-equivalent legacy maps", () => {
  const defaults = check([]);
  const selected = check(["arm_R", "arm_L"]);
  assert.deepEqual(defaults.props, selected.props);
  assert.deepEqual(defaults.poseIntent, { source: "operator", ids: [] });
  assert.deepEqual(selected.poseIntent.ids, ["arm_R", "arm_L"]);
  assert.deepEqual(buildPoseSelection([trophy], "cue").poseIntent, { source: "cue", ids: [trophy] });
  assert.deepEqual(buildPoseSelection(["constructor", "prototype", "__proto__", false, "arm_M"]).poseIntent.ids, []);
});

test("every two-item preset and subsequent delta leave compatible ownership", () => {
  const ids = [...ALL_AVATAR_PROPS, ...ALL_POSE_PARTS];
  for (const a of ids) for (const b of ids) {
    check([a, b]);
    check(editPoseSelection([a], [b]));
  }
  const conflict = check([trophy, fan, heart, red]).poseIntent;
  assert.deepEqual(conflict.ids, [trophy, red]);
  assert.deepEqual(conflict.skipped, [fan, heart]);
  assert.deepEqual(check([bowl, red, "arm_R"]).poseIntent.ids, [bowl]);
  assert.deepEqual(editPoseSelection([yellow, red], [bowl]), [bowl]);
  assert.deepEqual(editPoseSelection([bowl], [bowl]), []);
  assert.deepEqual(editPoseSelection([red, trophy], [fan]), [red, fan]);
});
