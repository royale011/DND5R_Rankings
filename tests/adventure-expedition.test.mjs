import assert from 'node:assert/strict';
import test from 'node:test';
import { occupiesGate, reportable, nextLeg } from '../strength/adventure/gatehouse.mjs';

test('a live friendly footprint also blocks closure; touching the frame is not enough', () => {
  assert.equal(occupiesGate([90, 0, 0]), true);
  for (const x of [87.5, 92.5]) assert.equal(occupiesGate([x, 0, 0]), false);
  assert.equal(occupiesGate([90, 6.5, 0]), false);
  assert.equal(occupiesGate([90, -6.49, 0]), true);
  assert.equal(occupiesGate([90, 0, 15]), false);
  assert.equal(occupiesGate([94, 0, 0], 10), true);
});
test('choose the reachable side before committing the action', () => {
  const v = { point: 97.5, door: { blocked: true, distance: Math.hypot(7.5, 5) } };
  assert.equal(nextLeg(v, 20), 92.5);
  assert.equal(nextLeg(v, 100), 100);
  assert.equal(nextLeg({ ...v, door: { blocked: false, distance: 8 } }, 20), 20);
  assert.equal(nextLeg({ ...v, door: { blocked: true, distance: 5 } }, 20), 20);
  assert.equal(nextLeg({ ...v, point: 70 }, 20), 20);
});
test('one brief agreed gesture cannot confer knowledge the sender lacks', () => {
  const ids = ['wizard', 'cleric', 'warlock', 'rogue'];
  const from = { id: 'wizard', able: true, free: true, saw: ids };
  const to = { id: 'cleric', able: true, clear: true, distance: 30, saw: ['cleric'] };
  assert.equal(reportable(ids, from, to), true);
  for (const change of [
    { saw: ids.slice(0, 3) },
    { saw: [...ids.slice(0, 3), 'cleric'] },
    { free: false },
    { able: false },
  ])
    assert.equal(reportable(ids, { ...from, ...change }, to), false);
  for (const change of [
    { saw: [] },
    { saw: ids },
    { id: 'wizard' },
    { distance: 31 },
    { able: false },
    { clear: false },
  ])
    assert.equal(reportable(ids, from, { ...to, ...change }), false);
});
