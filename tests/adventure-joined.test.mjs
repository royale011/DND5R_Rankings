import assert from 'node:assert/strict';
import test from 'node:test';
import { chamber, effort, concentrationDC } from '../strength/adventure/joined_hall.mjs';
import { stride } from '../strength/adventure/joined_dragon.mjs';
test('the room clock begins only on its declared cause and never rewinds', () => {
  for (const mode of ['room', 'arrival', 'threshold']) {
    assert.ok(chamber(false, mode, true, false, false));
    assert.ok(chamber(true, mode, false, false, false));
    assert.equal(chamber(false, mode, false, true, false), mode === 'threshold');
    assert.ok(chamber(false, mode, false, true, true));
  }
  assert.throws(() => chamber(false, 'unknown', false, false, false));
});
test('no second Dash for an affordable approach', () => {
  const job = { available: 30, speed: 30, always: false, bonus: true };
  assert.deepEqual(effort({ ...job, feet: 30 }), { allowance: 30, useBonus: false, main: false });
  assert.deepEqual(effort({ ...job, feet: 60 }), { allowance: 60, useBonus: true, main: false });
  assert.deepEqual(effort({ ...job, feet: 65 }), { allowance: 90, useBonus: true, main: true });
  assert.deepEqual(effort({ ...job, feet: 55, bonus: false }), {
    allowance: 60,
    useBonus: false,
    main: true,
  });
});
test('concentration checks respect the floor, rounding and maximum', () => {
  assert.deepEqual([1, 20, 21, 22, 59, 71].map(concentrationDC), [10, 10, 10, 11, 29, 30]);
});
test('a Pounce with no reachable target cannot buy movement', () => {
  const body = { F2: { x: -1, y: 10, w: 3 } },
    targets = [{ x: 0, y: 1, w: 1 }];
  const move = stride({
    walk: { initial: () => 0, price: () => [5, 0], move: () => assert.fail('no part move') },
    body,
    real: 'F2',
    at: new Map(),
    retired: new Set(),
    D: 'dragon',
    dist: (a, b) =>
      5 * Math.max(0, a.x - b.x - b.w + 1, b.x - a.x - a.w + 1, a.y - b.y - b.w + 1, b.y - a.y - a.w + 1),
  });
  assert.deepEqual(move(targets, 20, true), []);
  assert.deepEqual(body.F2, { x: -1, y: 10, w: 3 });
});
