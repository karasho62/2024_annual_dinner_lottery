import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync, writeFileSync, mkdtempSync, copyFileSync, unlinkSync, rmdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { digest, verify, indexInputs, profile } from '../audit.mjs';

// No test rewrites an installed asset or temporarily changes the authoring seal.
const workshop = fileURLToPath(new URL('../', import.meta.url));
const target = process.env.PAINTED_TEST_OUT || fileURLToPath(new URL(
  '../../../../langcore-live2d-studio/public/characters/onigiri_mc/painted/', import.meta.url));
const read = name => readFileSync(join(target, name));
const book = JSON.parse(read('manifest.json'));
const lock = JSON.parse(readFileSync(join(workshop, 'painted.lock.json')));

test('the sealed workshop inputs correspond to the complete book, including the mic and calibrated sockets', () => {
  assert.deepEqual(indexInputs(), lock.inputs);
  assert.deepEqual(verify(target, { locked: true }), lock);
  assert.deepEqual(book.profile, profile);
  assert.equal(Object.keys(book.sprites).length, 172);
  assert.equal(book.atlases.length, 2);
  assert.deepEqual(book.profile.sockets.mic.grip, [289,-35]);
  // Named pairs catch a missing shadow even when the total still matches.
  const trimmed = ['pinchA','pinchB','pinchC','pinchD','open','dish','tray','curve','rise','rollIn','dawn',
    'petal','rollOut','soft','arc','spread','folded','softGrip','half','receive','edgeOn'];
  const cropped = Object.keys(book.sprites).filter(k => book.sprites[k].crop);
  assert.equal(cropped.length, 42);
  assert.deepEqual(cropped.sort(), trimmed.flatMap(k => [k, 'shadow_'+k]).sort());
  const art = book.sprites;
  for(const k of ['hostPalm','hostMic','hostFingers','hollowL','hollowR','pinch_front','pinchD','dawn','softGrip','tray','shadow_tray','dish','shadow_dish','receive','shadow_receive','rise','shadow_rise','petal','shadow_petal','spread','shadow_spread']) assert.ok(art[k]);
  for(const k of ['mic','mic_item','mic_front']) assert.ok(!art[k]);
  for(const s of Object.values(art)){
    const [x,y,w,h] = s.uv;
    assert.ok(x >= 16 && y >= 16 && w > 0 && h > 0);
    if(!s.crop) continue;
    const [l,t,W,H] = s.crop;
    assert.ok(l>=0 && t>=0 && l+w<=W && t+h<=H);
  }
});

test('the launcher and the installed book agree on every name, including all transition shadows', async () => {
  const { default: launcher } = await import('../../../server/scripts/startShow.cjs');
  assert.deepEqual([...launcher.PAINTED_SPRITES].sort(), Object.keys(book.sprites).sort());
});

test('an incomplete or modified copy fails verification. Recomputing its revision does not change the seal', t => {
  const dir = mkdtempSync(join(tmpdir(), 'onigiri-art-test-'));
  const files = ['manifest.json', ...book.atlases.map(a => a.name)];
  t.after(() => {
    for(const filename of files) {
      try { unlinkSync(join(dir,filename)); } catch(e) { if(e.code !== 'ENOENT') throw e; }
    }
    rmdirSync(dir);
  });
  const put = (name, bytes) => writeFileSync(join(dir, name), bytes);
  const check = () => verify(dir, { locked:true });
  put('manifest.json',read('manifest.json'));
  assert.throws(check,/ENOENT/);
  for(const a of book.atlases) copyFileSync(join(target,a.name), join(dir,a.name));
  const plate = book.atlases[0].name;
  const bytes = read(plate);
  bytes[1800] ^= 1;
  put(plate,bytes);
  assert.throws(check,/digest/);
  put(plate,read(plate));
  const attempts = [
    b => { b.sprites.hollowL.uv[3]++; },
    b => { b.sprites.foreRUp.alpha[5]++; },
    b => { b.sprites.idle.rgba = 'b'.repeat(64); },
    b => { b.sprites.soft.crop[0]--; },
    b => { b.sprites.shadow_petal.crop[1]--; },
    b => { delete b.sprites.spread.crop; },
    b => { b.sprites.hostPalm.h++; },
    b => { delete b.sprites.hostMic; },
    b => { b.atlases[0].name = '../external.png'; },
    b => { b.atlases[1].rgba = '0'.repeat(64); },
    b => { b.inputRevision = 'e'.repeat(64); },
    b => { b.profile.axis++; },
  ];
  for(const mutate of attempts) {
    const clone = structuredClone(book);
    mutate(clone);
    put('manifest.json',JSON.stringify(clone));
    assert.throws(check,/revision/);
    const {revision, ...payload} = clone;
    clone.revision = digest(JSON.stringify(payload));
    put('manifest.json',JSON.stringify(clone));
    assert.throws(check,/sealed|fingerprint|registration profile/);
  }
  put('manifest.json',read('manifest.json'));
  assert.deepEqual(check(),lock);
});
