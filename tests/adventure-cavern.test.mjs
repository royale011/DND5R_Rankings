import assert from 'node:assert/strict';
import test from 'node:test';
import { decide, speak } from '../strength/adventure/cavern_choice.mjs';

const ordinary = Object.freeze({ reserve: 1, caution: 1 });
const view = Object.freeze({
  hp: 70,
  buffer: 0,
  charges: 2,
  boost: 10,
  peak: 13,
  loss: 13,
  homeward: false,
  seen: 390,
  path: 510,
  marked: false,
});
const call = Object.freeze({
  mode: 'judged',
  injured: true,
  known: true,
  near: false,
  urgent: false,
  urgentBefore: false,
  returning: true,
  atEnd: true,
});

test('Only experienced losses, known order and personal route are consulted', () => {
  const allowed = (v) =>
    new Proxy(v, {
      get(o, k) {
        assert.ok(Object.hasOwn(o, k));
        return o[k];
      },
    });
  assert.deepEqual(decide(allowed(view), allowed(ordinary)), {
    renew: true,
    retreat: false,
    urgent: false,
    near: true,
  });
  assert.equal(speak(allowed(call)), false);
  assert.equal(decide({ ...view, path: 515 }, ordinary).near, false);
  assert.equal(decide({ ...view, seen: null }, ordinary).near, false);
  assert.throws(() => decide({ ...view, hp: 0 }, ordinary));
  assert.throws(() => decide({ ...view, loss: 14 }, ordinary));
});

test('No damage, no bonus action or voice spent on the next predicted attack', () => {
  assert.equal(decide({ ...view, peak: 0, loss: 0 }, ordinary).renew, false);
  for (const mode of ['quiet', 'first', 'last', 'judged']) {
    assert.equal(speak({ ...call, mode, injured: false, urgent: true }), false);
  }
});

test('Do not stack HP or silently spend the last use', () => {
  assert.equal(decide({ ...view, buffer: 1 }, ordinary).renew, false);
  const last = { ...view, hp: 14, charges: 1 };
  assert.equal(decide(last, ordinary).renew, false);
  assert.equal(decide(last, { ...ordinary, reserve: 2 }).renew, true);
  assert.equal(decide({ ...last, hp: 13 }, ordinary).renew, true);
  assert.equal(decide({ ...last, hp: 13, charges: 0 }, ordinary).renew, false);
});

test('Pay first, then reconsider the risk of turning back', () => {
  const hurt = { ...view, hp: 10, loss: 20, peak: 20 };
  assert.equal(decide(hurt, ordinary).retreat, true);
  assert.equal(decide({ ...hurt, boost: 30 }, ordinary).retreat, false);
  assert.equal(decide({ ...hurt, boost: 30 }, { ...ordinary, caution: 2 }).retreat, true);
  assert.equal(decide({ ...hurt, marked: true }, ordinary).retreat, false);
  assert.equal(decide({ ...hurt, homeward: true }, ordinary).retreat, false);
  assert.equal(decide({ ...hurt, loss: 0 }, ordinary).retreat, true);
});

test('An urgent scout can speak before another attack, or after its actual move', () => {
  const urgent = { ...call, urgent: true, atEnd: false };
  assert.equal(speak(urgent), false);
  assert.equal(speak({ ...urgent, returning: false }), true);
  assert.equal(speak({ ...urgent, atEnd: true }), true);
  assert.equal(speak({ ...call, urgentBefore: true }), false);
  assert.equal(speak({ ...call, urgentBefore: true, near: true }), true);
  assert.equal(speak({ ...call, urgentBefore: true, known: false }), true);
  assert.equal(speak({ ...urgent, mode: 'quiet' }), false);
  assert.equal(speak({ ...urgent, mode: 'first' }), true);
  assert.equal(speak({ ...call, mode: 'last' }), true);
});
