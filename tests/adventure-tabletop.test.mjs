import assert from 'node:assert/strict';
import test from 'node:test';
import { decide, emphasis, setting, styles } from '../strength/adventure/tabletop_choice.mjs';
const bard = {
  slots: [4, 2, 3, 2, 1],
  door: true,
  veil: true,
  word: true,
  spareTime: true,
  consent: true,
};
const news = { kind: 'battle', at: 30, public: true },
  sound = { kind: 'alarm', at: 30, public: false };
const down = { kind: 'fall', at: 36, public: true },
  call = { kind: 'request', at: 54, public: false };
const policy = (s, at, items, patch = {}) => decide(s, at, 300, items, { ...bard, ...patch });

test('The public table cannot place a listener or authorize departure for A or B', () => {
  for (const s of ['standard', 'private', 'extended', 'bold', 'careful']) {
    const a = policy(s, 48, [news, down]);
    assert.equal(a.canGo, false);
    assert.equal(a.start, 300);
    assert.equal(a.protect, false);
  }
  assert.equal(policy('open', 35, [news]).canGo, false);
  assert.equal(policy('open', 36, [news]).canGo, true);
  assert.equal(policy('open', 36, [news, down]).protect, true);
  assert.deepEqual(
    policy('open', 36, [news, down]),
    policy('open', 36, [news, { ...down, i: 60, hp: 0, save: [1, 1] }]),
  );
  assert.equal(policy('private', 300, []).canGo, true);
});
test('An audible disturbance motivates a check, urgency still depends on the table', () => {
  assert.equal(policy('private', 36, [news, sound, down]).canGo, true);
  assert.equal(policy('private', 36, [news, sound, down]).jump, false);
  assert.equal(policy('standard', 36, [news, sound, down]).jump, true);
  assert.equal(policy('private', 60, [call]).jump, true);
  assert.equal(policy('standard', 36, [news, sound, { ...down, at: 37 }]).protect, false);
  assert.equal(policy('standard', 36, [news, sound, down]).protect, true);
  assert.equal(policy('standard', 299, [{ ...sound, at: 298 }]).canGo, false);
  assert.equal(policy('standard', 300, [{ ...sound, at: 298 }]).canGo, true);
});
test('Reserve actual choices and return resources before adding protection', () => {
  for (const patch of [
    { word: false },
    { door: false },
    { consent: false },
    { veil: false },
    { spareTime: false },
    { slots: [4, 1, 3, 3, 1] },
    { slots: [4, 2, 3, 1, 1] },
  ]) {
    assert.equal(policy('standard', 36, [news, sound, down], patch).protect, false);
  }
  for (const s of Object.keys(styles))
    assert.equal(
      policy(s, 36, [news, sound, down], { slots: [], door: false, veil: false, word: false }).jump,
      false,
    );
  assert.equal(policy('careful', 36, [news, sound, down]).protect, false);
  assert.equal(policy('bold', 36, [news, sound]).reckless, true);
  assert.throws(() => setting('oracle'));
});
test('A planned set piece may react only to a clean first leg. No score or identity inputs.', () => {
  const one = {
    stop: 'returned',
    log: { alarm: null },
    receipts: [
      [0, 0, 0, 'hide'],
      [0, 0, 0, 'unlock'],
    ],
  };
  assert.equal(emphasis('standard', one), false);
  assert.equal(emphasis('extended', one), true);
  assert.equal(emphasis('extended', { ...one, score: 0, identity: 'other' }), true);
  for (const v of [
    { stop: 'B6' },
    { log: { alarm: true } },
    { receipts: [...one.receipts, one.receipts[1]] },
    { receipts: [] },
  ]) {
    assert.equal(emphasis('extended', { ...one, ...v }), false);
  }
});
