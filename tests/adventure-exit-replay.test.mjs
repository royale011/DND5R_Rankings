import test from 'node:test';
import assert from 'node:assert/strict';
import { orders, route, stoppedHere } from '../strength/adventure/exit_orders.mjs';
const full = [{ humming: true }, { humming: true }, { humming: true }];
const quiet = [{ humming: false }, ...full.slice(1)];
const act = (name, t, pillars = full, available = true) =>
  route(name, t, 'wizard', '13', pillars, false, available);
test('local observations only, reaction and exit work are separate', () => {
  for (const name of orders) {
    assert.equal(route(name, 3, 'wizard', '11c', full, false, true), 'exit');
    assert.equal(route(name, 4, 'wizard', 'passage-13', full, false, true), 'exit');
    assert.equal(route(name, 3, 'wizard', '13', full, true, true), 'carry');
    assert.equal(act(name, 3, quiet), 'exit');
    assert.equal(act(name, 4, full, false), 'exit');
    assert.equal(act(name, 5), 'exit');
  }
  assert.throws(() => act('clairvoyant', 3));
  assert.equal(stoppedHere({ room: '13', pillars: quiet }), true);
  assert.equal(stoppedHere({ room: '13', pillars: full }), false);
  assert.equal(stoppedHere({ room: '11c', pillars: quiet }), false);
});
test('the last main action cannot also be a Dash', () => {
  assert.equal(act('hold', 3), 'work');
  assert.equal(act('advance', 3), 'work-and-walk');
  assert.equal(act('signal', 3), 'work-and-listen');
  assert.equal(act('hold', 4), 'exit');
  assert.equal(act('insist', 4), 'work-and-walk');
  assert.equal(act('joint', 4), 'exit');
});
test('one silent pillar terminates extra expenditure only in the revised policy', () => {
  for (let round = 0; round <= 2; round++) {
    assert.equal(act('base', round, quiet), 'work');
    assert.equal(act('conserve', round, quiet), 'exit');
    assert.equal(act('joint', round, quiet), 'exit');
    assert.equal(act('joint', round, full), 'work');
  }
  assert.equal(act('early', 2), 'exit');
  assert.equal(act('joint', 3), 'work-and-listen');
});
