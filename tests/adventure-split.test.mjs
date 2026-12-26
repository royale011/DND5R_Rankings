import test from 'node:test';
import assert from 'node:assert/strict';
import { localOrder } from '../strength/adventure/split_rally.mjs';
import { onField } from '../strength/adventure/contest_rounds.mjs';
import { blocked } from '../strength/adventure/split_return.mjs';
import { dispatch, command } from '../strength/adventure/split_options.mjs';

const guide = { id: 'rogue', pc: true, hp: 32, actor: { dead: false }, point: [165, 90, 0] };
test('the last position is not an area target or an obstacle after a real departure', () => {
  for (const hp of [0, 32]) {
    const traveller = { ...guide, hp };
    assert.ok(onField(traveller));
    assert.ok(blocked(guide.point, [traveller]));
    traveller.escaped = true;
    assert.equal(onField(traveller), false);
    assert.equal(blocked(guide.point, [traveller]), false);
  }
  assert.equal(onField({ ...guide, hp: 0, actor: { dead: true } }), false);
  assert.ok(blocked([155, 95, 0], [{ id: 'Sablewing', point: [150, 90, 0], hp: 1 }]));
});

test('only the actual bearers who can leave take the road', () => {
  const team = ['rogue', 'warlock'];
  const objects = [{ id: 'B6-gem', holder: 'rogue' }, { id: 'B13-gem', holder: 'warlock' }];
  const local = { team, ready: team, objects };
  assert.deepEqual(localOrder(local), team);
  assert.deepEqual(localOrder({ ...local, ready: ['rogue'] }), []);
  assert.deepEqual(localOrder({ ...local, team: ['rogue'] }), []);
  assert.deepEqual(localOrder({ ...local, objects: objects.slice(0, 1) }), []);
  objects[1].holder = 'rogue';
  assert.deepEqual(localOrder(local), ['rogue']);
});

test('a missed rendezvous reveals neither a casualty nor an empty square', () => {
  const at = { plan: 'fetch', elapsed: 6, delay: 6, missing: true, cargo: 1, credentials: true, slots: 2, knownPile: true };
  for (const secrets of [{ hp: 0, enemy: 1 }, { hp: 50, enemy: 0, occupied: true }]) {
    assert.equal(dispatch({ ...at, ...secrets }), 'pile');
  }
  assert.equal(dispatch({ ...at, delay: 18 }), 'wait');
  assert.equal(dispatch({ ...at, missing: false }), 'wait');
  assert.equal(dispatch({ ...at, cargo: 2 }), 'delivered-first');
  assert.equal(dispatch({ ...at, credentials: false }), 'no-route');
  assert.equal(dispatch({ ...at, knownPile: false }), 'pad');
  assert.equal(dispatch({ ...at, slots: 1 }), 'no-return-reserve');
  assert.equal(dispatch({ ...at, plan: 'risk', slots: 1 }), 'pad');
  assert.equal(dispatch({ ...at, plan: 'risk', slots: 0 }), 'no-return-reserve');
});

test('the entry turn can take a loose gem but cannot fund another jump', () => {
  const take = { adapterId: 'take', item: 'B13-gem', channel: 'free' };
  const jump = { adapterId: 'split-jump' };
  const local = { here: 'pile', approach: true, attempts: [jump, take] };
  assert.equal(command(local), take);
  assert.equal(command({ ...local, freed: true }), null);
  assert.equal(command({ ...local, freed: true, approach: false }), jump);
  assert.equal(command({ ...local, here: 'pad' }), null);
});
