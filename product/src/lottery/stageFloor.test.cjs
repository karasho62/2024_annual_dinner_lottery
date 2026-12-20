const test = require("node:test");
const assert = require("node:assert/strict");
const { parseBounds, geometry, lanes, plan, advance, journey } = require("./stageFloor.cjs");

const wide = { box: [.01, .02, .98, .96], feet: [.50, .93] };
test("accept only finite, ordered bounds, clamp normalized tracking and preserve the ground anchor in flight", () => {
  for (const row of [null, {}, { ...wide, box: [0, 0, 0, 0] }, { ...wide, feet: [0, NaN] },
    { ...wide, feet: [.5] }, { ...wide, box: [0, 0, 1, 2] }, { ...wide, box: [.9, 0, .6, .9] }]) {
    assert.equal(parseBounds(row), null);
  }
  assert.equal(parseBounds({ ...wide, moveX: 2 }).moveX, 1);
  const takeoff = geometry(1920, 1080, wide);
  const high = geometry(1920, 1080, { ...wide, box: [.13, .001, .8, .68] });
  assert.equal(takeoff.floor, high.floor);
  assert.ok(high.pose[3] < 0);
  assert.ok(high.pose[1] < takeoff.pose[1]);
});

test("free motion cannot cross a protected island even when the destination is clear", () => {
  const body = geometry(1920, 1080, wide);
  const spans = lanes(1920, 1080, body, [{ left: 700, right: 1100, top: 450, bottom: 1000 }]);
  assert.equal(spans.length, 2);
  assert.equal(plan(spans, 1600, 240).target, spans[0][1]);
  assert.equal(plan(spans, 1600, 240).reenter, false);
  assert.equal(plan(spans, 1600, 820).reenter, true);
  assert.equal(plan([], 1600, 200), null);
  assert.equal(plan(spans, 240, 1600).target, spans[1][0]);
});

test("asymmetric hands can reframe feet without resetting a safe list-side position", () => {
  const list = [{ left: 0, right: 1519, top: 0, bottom: 1080 }];
  let x = 1718;
  for (const foot of [.5, .4, .6, .41, .58]) {
    const body = geometry(1920, 1080, { ...wide, feet: [foot, .92] });
    assert.ok(Math.abs(body.footOffset) <= body.w * .101);
    const path = plan(lanes(1920, 1080, body, list), x, x);
    assert.equal(path.reenter, false);
    assert.equal(path.target, x);
    assert.ok(x + body.pose[0] > list[0].right);
  }
});

test("walk and run send a signed travel budget matching integrated movement at real frame rates", () => {
  for (const speed of [.205, .56]) for (const distance of [36, -1460, 770]) {
    const trip = journey(distance, 0, 1920, 360, speed);
    assert.equal(trip.travelX * 360, distance);
    for (const hz of [30, 60, 100]) {
      let now = 0, frame = { x: 0, velocity: 0 };
      while (frame.x !== distance && now < 10000) {
        frame = advance(frame.x, distance, frame.velocity, 1000 / hz, 1920, speed);
        now += 1000 / hz;
      }
      assert.ok(Math.abs(now - trip.durationMs) < 100, [now, trip.durationMs]);
    }
  }
});

test("a prop jump fits in the reserved portrait strip at every standard layout and size", () => {
  const { projectionLayout } = require("./revealLayout.cjs");
  for (const [w, h] of [[1024,768], [1280,720], [1920,1080], [2560,1440], [3840,2160], [2560,1080], [1080,1920]]) {
    const body = geometry(w, h, wide);
    for (const count of [1,2,3,4,5,10,12,20]) {
      for (const slot of ["corner-left","corner-right"]) {
        const l = projectionLayout({ width: w, height: h, count, slot });
        const panel = { top: 0, bottom: h, left: l.left, right: w - l.right };
        const spans = lanes(w, h, body, [panel]);
        assert.equal(spans.length, 1);
        for (const target of [-9000, w / 2, 9000]) {
          const { target: x } = plan(spans, target);
          assert.ok(x + body.swept[0] >= 0 && x + body.swept[2] <= w);
          assert.ok(x + body.swept[2] <= l.left || x + body.swept[0] >= w - l.right);
        }
      }
    }
  }
});

test("a layout change, direction reversal or a delayed render tick never permits a jump or overshoot", () => {
  let x = 250, velocity = 0;
  for (let i = 0; i < 500; i++) {
    const goal = i < 73 ? 1620 : 250;
    const next = advance(x, goal, velocity, i % 40 === 0 ? 2000 : 16, 1920, .205);
    assert.ok(Math.abs(next.x - x) < 16);
    assert.ok(Math.abs(next.x - goal) <= Math.abs(x - goal));
    x = next.x;
    velocity = next.velocity;
  }
  assert.equal(x, 250);
});
