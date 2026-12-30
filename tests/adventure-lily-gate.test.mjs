import assert from 'node:assert/strict';
import { test } from 'node:test';
import { faces } from '../strength/adventure/lily_gate.mjs';
test('the gate probabilities count full d20s, including attempts at disadvantageously low modifiers', () => {
  for (const dc of [10, 15, 20])
    for (let b = -2; b < 11; b++)
      for (const adv of [false, true]) {
        let yes = 0;
        for (let i = 1; i <= 20; i++)
          for (let j = 1; j <= 20; j++) yes += Number((adv ? Math.max(i, j) : i) + b >= dc);
        assert.equal(faces(b, adv, dc), yes);
      }
  assert.equal(faces(5, true), 319);
  assert.equal(faces(7, true), 351);
  assert.throws(() => faces(5, 'true'));
});
