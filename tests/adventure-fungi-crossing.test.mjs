import test from 'node:test';
import assert from 'node:assert/strict';
import { crossing } from '../strength/adventure/fungi_crossing.mjs';

test('pay the full extra five feet when crossing one aligned unconscious enemy', () => {
  const target = { id: 'archer', point: [0, 0], down: false },
    down = { id: 'cleric', point: [60, 0], down: true };
  for (const speed of [15, 20, 30]) {
    const route = crossing([65, 0], target.point, [down, target], speed, 5);
    assert.deepEqual(route, { to: [70 - speed, 0], through: 'cleric', extra: 5, feet: speed });
    assert.ok(Math.hypot(route.to[0] - 60, route.to[1]) >= 5);
  }
  const vertical = crossing([0, 35], [0, 0], [{ ...down, point: [0, 30] }], 30, 5);
  assert.deepEqual(vertical.to, [0, 10]);
});

test('no free traversal of a conscious enemy or an oblique or blocked space', () => {
  const down = { id: 'cleric', point: [60, 0], down: true };
  for (const group of [
    [],
    [{ ...down, down: false }],
    [{ ...down, point: [60, 1] }],
    [down, { ...down, point: [40, 0] }],
    [down, { ...down, point: [45, 0] }],
  ])
    assert.equal(crossing([65, 0], [0, 0], group, 30, 5), null);
  assert.equal(crossing([65, 0], [0, 0], [down], 14, 5), null);
});
