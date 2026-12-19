import { test } from 'node:test';
import assert from 'node:assert/strict';
import { traceCourse } from '../strength/adventure/aid_relay.mjs';
import { handover } from '../strength/adventure/aid_handover.mjs';

test('no secondhand route without a complete trace to a visible destination', () => {
  const steps = [
    { from: 'cove', to: 'first', feet: 10, at: 7, id: 'a', obstructed: false },
    { from: 'first', to: 'site', feet: 15, at: 13, id: 'b', obstructed: false },
  ];
  const end = { id: 'b', at: 13, from: 'cove', to: 'site' };
  const measure = (f) => (f === 'cove' ? [10, 0, 0] : [0, -15, 0]);
  assert.equal(traceCourse(steps, null, measure), null);
  assert.deepEqual(traceCourse(steps, end, measure).offset, [10, -15, 0]);
  for (const edit of [{ from: 'elsewhere' }, { at: 7 }, { obstructed: true }, { feet: 25 }, { id: 'other' }]) {
    assert.throws(() => traceCourse([steps[0], { ...steps[1], ...edit }], end, measure));
  }
  assert.throws(() => traceCourse(steps, end, () => [29, 0, 0]));
});

test('a present fire cannot confer an unavailable slot or trigger a second rally', () => {
  let offers = 0;
  const view = () => ({
    observation: { visible: { at: 'fire-safe', fireOut: false } },
    attempts: [{ adapterId: 'rally' }],
  });
  const turn = (who, choose) => {
    offers++;
    assert.equal(who, 'cleric');
    assert.equal(choose(view()), undefined);
  };
  assert.equal(handover({ view }, { turn, closing: true }), false);
  assert.equal(handover({ view }, { turn, closing: false }), false);
  assert.equal(offers, 1);
});
