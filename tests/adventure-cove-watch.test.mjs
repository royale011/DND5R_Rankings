import test from 'node:test';
import assert from 'node:assert/strict';
import { grid } from '../strength/adventure/grid_geometry.mjs';
import { attention, notice, quiet } from '../strength/adventure/cove_attention.mjs';
import { observe, trailTime, lookInFog } from '../strength/adventure/cove_haze.mjs';
import { sound, personal } from '../strength/adventure/cove_hinge.mjs';
import { decideWatch, stayedAtFixture } from '../strength/adventure/cove_focus.mjs';
import { spendOn } from '../strength/adventure/cove_inspire.mjs';
import { visit } from '../strength/adventure/cove_routes.mjs';

const guard = { view: true, visible: true, hears: false, watch: false, passive: 16, dc: 17 };
test('a view is not a watch, and a watch never sees through a wall', () => {
  assert.equal(notice(guard), null);
  assert.equal(notice({ ...guard, watch: true }), 'observed');
  assert.equal(notice({ ...guard, watch: true, view: false }), null);
  assert.equal(notice({ ...guard, watch: true, visible: false }), null);
  assert.equal(notice({ ...guard, watch: true, visible: false, blind: true }), 'blindsight');
  assert.equal(notice({ ...guard, watch: true, visible: false, blind: true, view: false }), null);
});
test('keep hearing independent of magic, poor vision and passive disadvantage', () => {
  const edge = { ...guard, dc: 16 };
  assert.equal(notice(edge), 'passive-sight');
  assert.equal(observe(edge), null);
  assert.equal(observe({ ...edge, hears: true }), 'passive-hearing');
  assert.equal(observe({ ...edge, visible: false, hears: true }), 'passive-hearing');
  assert.equal(observe({ ...edge, visible: false, hears: true, disadvantaged: true }), null);
  assert.equal(observe({ ...edge, disadvantaged: true, dc: 11 }), 'passive-sight');
});
test('no second check for a fresh channel of the same search', () => {
  const p = { seed: 5, die: 20, key: 'search/west/pirate-1', view: guard };
  assert.equal(lookInFog({ ...p, view: { ...guard, hears: true } }).used, 20);
  assert.equal(lookInFog({ ...p, view: { ...guard, hears: true } }).other, null);
  const x = lookInFog(p);
  assert.ok(x.other > 0 && x.other <= 20);
  assert.equal(x.used, x.other);
  assert.equal(lookInFog({ ...p, die: null }).used, null);
});
test('only the responding observer can watch continued work on the lock', () => {
  const lastLook = { at: 90, cue: { key: 'pick', who: 'mage-2' } };
  const o = { table: 'working', g: { id: 'mage-2' }, now: 90, key: 'pick', lastLook };
  assert.ok(decideWatch(o));
  for (const update of [
    { now: 96 },
    { key: 'step' },
    { lastLook: null },
    { g: { id: 'pirate-1' } },
    { table: 'listen' },
  ]) {
    assert.ok(!decideWatch({ ...o, ...update }));
  }
});
test('the mover is not frozen at the source of a sound', () => {
  const event = {
    key: 'west',
    point: [235, 245, 0],
    view: true,
    visible: true,
    cue: { aimed: true, feature: 'west' },
  };
  assert.ok(stayedAtFixture(event));
  assert.equal(stayedAtFixture({ ...event, point: [240, 245, 0] }), false);
  assert.equal(stayedAtFixture({ ...event, visible: false }), false);
  assert.deepEqual(sound(event.key, event.point), [240, 245, 0]);
  assert.deepEqual(sound('pick', [300, 230, 0]), [305, 230, 0]);
  assert.deepEqual(sound('step', event.point), event.point);
  assert.equal(personal(event, 'cue'), false);
  assert.equal(personal(event, 'source'), true);
  assert.throws(() => sound('swing', event.point));
});
test('no instant search or second action from a repeated sound', () => {
  const guards = Array.from({ length: 7 }, (_, i) => ({
    id: 'test-' + i,
    point: [0, 0, 0],
    passive: 10,
  }));
  const w = attention({ table: 'usual', rule: grid(), guards, seed: 5 });
  const point = [5, 0, 0];
  const e = { point, at: 30, area: 'lock', key: 'pick', noise: 'lock/1', magic: true, dc: 29 };
  w.commit(e);
  assert.equal(w.report().looks.length, 0);
  w.respond({ ...e, at: 36 });
  w.commit({ ...e, at: 36, noise: 'lock/2' });
  w.respond({ ...e, at: 42 });
  assert.equal(w.report().looks.length, 1);
  assert.equal(w.report().signals.length, 1);
  assert.equal(w.report().alarm, null);
  assert.deepEqual(w.report().contacts[0].dice, quiet(5, 'lock/1'));
});
test('potentially skipped opportunities cannot be charged later', () => {
  const guards = Array.from({ length: 7 }, (_, i) => ({ id: String(i), point: [0, 0, 0], passive: 10 }));
  const w = attention({ table: 'usual', rule: grid(), guards, seed: 5 });
  const e = { point: [5, 0, 0], at: 30, area: 'west', key: 'west', noise: 'west', magic: false, dc: 22 };
  w.commit(e);
  assert.throws(() => w.respond({ ...e, at: 42 }));
});
test('inspiration needs a failed test and does not defeat a passive observer', () => {
  for (const plan of ['reserve', 'tools', 'first']) {
    assert.equal(spendOn(plan, 'Stealth', 2, true), false);
    assert.equal(spendOn(plan, 'Tools', 1, true), false);
    assert.equal(spendOn(plan, 'Perception', 1, false), false);
    assert.ok(spendOn(plan, 'Tools', 1, false));
  }
  assert.ok(spendOn('first', 'Stealth', 1, false));
  assert.equal(spendOn('reserve', 'Stealth', 1, false), false);
  assert.ok(spendOn('reserve', 'Stealth', 2, false));
  assert.equal(spendOn('tools', 'Stealth', 2, false), false);
});
test('regional travel and tactical movement have separate units', () => {
  assert.equal(trailTime({ miles: 6, affected: 1 }), 8400);
  assert.equal(trailTime({ miles: 6, affected: 0.5 }), 7800);
  assert.equal(trailTime({ miles: 6, affected: 1, present: false }), 7200);
  assert.equal(trailTime({ miles: 6, affected: 1, allied: true }), 7200);
  assert.throws(() => trailTime({ miles: 6, affected: 7 }));
  const lane = visit(['shore', 'west', 'vault']);
  assert.equal(lane.length, 82);
  assert.equal(grid().distance(lane[62], lane[63]), 5);
});
