import assert from 'node:assert/strict';
import test from 'node:test';
import { observe, reach } from '../strength/adventure/harbour_policy.mjs';

const view = Object.freeze({
  moving: true,
  past: false,
  exposed: true,
  observedAttack: false,
  freshRequest: false,
  lastWatch: null,
  now: 24,
  able: true,
});
const known = Object.freeze({
  pace: 30,
  hasWord: true,
  first: 1,
  canSpeak: true,
  canDash: true,
  canAct: true,
  freeHand: true,
  burden: true,
  consent: true,
  door: true,
  fourth: 1,
  canLand: true,
});
const leg = (step, gap) => ({ step, gap, visible: true, observed: true });

test('Moving tells us neither the next attack nor a safe arrival', () => {
  const hostile = new Proxy(view, {
    get(data, key) {
      assert.ok(Object.hasOwn(data, key));
      return data[key];
    },
  });
  assert.equal(observe(hostile), 'unconfirmed');
  assert.equal(observe({ ...view, observedAttack: true }), 'observe');
  assert.equal(observe({ ...view, past: true, exposed: false }), 'clear-post');
  assert.equal(observe({ ...view, moving: false, past: true }), 'unconfirmed');
  assert.equal(observe({ ...view, able: false, freshRequest: true }), 'unavailable');
});
test('One message does not license an infinite watch', () => {
  assert.equal(observe({ ...view, freshRequest: true }), 'observe');
  assert.equal(observe({ ...view, lastWatch: 18, freshRequest: true }), 'unconfirmed');
  assert.equal(observe({ ...view, lastWatch: 18, observedAttack: true }), 'observe');
  assert.equal(observe({ ...view, lastWatch: 24, observedAttack: true }), 'unconfirmed');
});
test('No healing through a wall and no unpaid resources', () => {
  const path = [leg(0, 65), leg(5, 60)];
  assert.deepEqual(reach({ ...known, path }), { mode: 'word', effort: 5 });
  for (const denial of [{ hasWord: false }, { first: 0 }, { canSpeak: false }]) {
    assert.equal(reach({ ...known, path, ...denial }).mode, 'withdraw');
  }
  assert.equal(reach({ ...known, path: [leg(0, 65), { ...leg(5, 60), visible: false }] }).mode, 'withdraw');
  assert.equal(reach({ ...known, path: [{ ...leg(0, 65), observed: false }, leg(5, 60)] }).mode, 'withdraw');
});
test('A bonus action is still available after Dash, but not a second main action', () => {
  const path = [leg(0, 115), ...Array.from({ length: 11 }, (_, i) => leg(5, 110 - 5 * i))];
  assert.equal(reach({ ...known, path }).mode, 'word');
  assert.equal(reach({ ...known, path, canDash: false }).mode, 'withdraw');
  assert.equal(reach({ ...known, path: [leg(35, 5)], first: 0 }).mode, 'withdraw');
  assert.equal(reach({ ...known, path: [leg(5, 5)] }).mode, 'door');
  assert.equal(reach({ ...known, path: [leg(5, 5)], consent: false }).mode, 'word');
  assert.equal(reach({ ...known, path: [leg(5, 5)], consent: false, first: 0 }).mode, 'aid');
});
