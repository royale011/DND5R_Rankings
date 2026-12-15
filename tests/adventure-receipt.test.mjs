import test from 'node:test';
import assert from 'node:assert/strict';
import { appoint, stopAt, witnesses, evidence } from '../strength/adventure/receipt_hall.mjs';
import { safeCentre } from '../strength/adventure/corridor_target.mjs';
import { referee } from '../strength/adventure/event_jobs.mjs';

test('appoint before the offer; witnesses remain distinct from the assignment', () => {
  assert.equal(appoint('relief', 'Rogue', 'Wizard', true), 'Rogue');
  assert.equal(appoint('relief', 'Rogue', 'Wizard', false), 'Wizard');
  assert.equal(appoint('fixed', 'Rogue', 'Wizard', false), 'Rogue');
  assert.equal(appoint('nearest', 'Rogue', 'Wizard', true), 'Wizard');
  assert.throws(() => appoint('unknown', 'a', 'b', true));
  const w = witnesses(['A', 'B'], ['a', 'b', 'c', 'd'], 'test');
  assert.equal(new Set(w.predicates.map((p) => p.id)).size, 8);
  assert.equal(w.objectives.length, 2);
  assert.throws(() =>
    evidence({ outcome: () => [{ value: true, total: 4, scorable: true, delivered: ['a'] }] }),
  );
});

test('an observation is finite and cannot manufacture time', () => {
  assert.equal(stopAt(65, 'field'), 65);
  assert.equal(stopAt(65, 'four'), 14465);
  assert.throws(() => stopAt(65, 'all-safe'));
  assert.throws(() => stopAt(-1, 'hour'));
});
test('only points on the known floor are considered', () => {
  const space = { dist: () => 5, copy: () => ({}) },
    fallback = { x: 1, y: 1 };
  const target = safeCentre(
    space,
    'Wizard',
    ['a', 'b'],
    ['c'],
    (pos, name) => (name === 'c' ? pos.x < 0 : pos.y === -11),
    fallback,
  );
  assert.ok(target.x >= 0 && target.y === -11);
  assert.equal(
    safeCentre(space, 'Wizard', ['a'], ['c'], () => true, fallback),
    fallback,
  );
});
test('an extra d20 cannot change an independent job or the same item on its next opening', () => {
  const base = referee('3D', 129, null, true, false);
  const other = referee('3D', 129, null, true, true);
  const roll = (job) => job('cooldown', 'worlds-cloth')(8);
  assert.equal(roll(base), roll(other));
  other('cooldown', 'expedition-well')(8);
  other('swipe', '2')(20);
  assert.equal(roll(base), roll(other));
});
