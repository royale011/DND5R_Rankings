import test from 'node:test';
import assert from 'node:assert/strict';
import { offer, take } from '../strength/adventure/relief_cave.mjs';

const casualty = { id: 'cleric', point: [-10, 5], down: true, dead: false };
const plan = {
  main: true,
  bonus: true,
  actorId: 'wizard',
  canAct: true,
  freeHands: 1,
  point: [-10, 0],
  own: { hp: 2 },
  speed: 30,
  movement: 30,
  allies: [casualty],
  foes: [],
};
const decide = (v, original = 'pull', links = [], legs = 0) =>
  offer(v, { kind: original }, links, { legs, detached: false }, () => ({ pace: 15, method: 'hold' }));

test('only count both occupied points beyond the assembly line', () => {
  const a = decide(plan);
  assert.equal(a.cost, 20);
  assert.ok(a.clear && a.pair.every((p) => p[0] <= -20 + 1e-6));
  assert.ok(take(a, 'line'));
  assert.equal(take(a, 'prior'), false);
  const half = decide({ ...plan, movement: 10 });
  assert.ok(!half.clear && take(half, 'step') && !take(half, 'guard'));
  assert.ok(take({ ...half, hp: 7 }, 'guard'));
  assert.throws(() => take(half, 'future-roll'));
});

test('only a free actor may take over a reachable, unclaimed patient', () => {
  for (const patch of [
    { canAct: false },
    { prone: true },
    { main: false },
    { freeHands: 0 },
    { movement: 0 },
  ])
    assert.equal(decide({ ...plan, ...patch }), null);
  assert.equal(decide(plan, 'reach'), null);
  assert.equal(decide(plan, 'carry'), null);
  assert.equal(decide(plan, 'pull', [['warlock', 'cleric']]), null);
  assert.equal(decide(plan, 'pull', [], 4), null);
  for (const patch of [{ down: false }, { dead: true }, { point: [-21, 1] }])
    assert.equal(decide({ ...plan, allies: [{ ...casualty, ...patch }] }), null);
});

test('reserve the action and actually pay the approach before dragging', () => {
  const v = { ...plan, point: [5, 5] };
  assert.equal(decide({ ...v, movement: 10 }), null);
  const a = decide(v);
  assert.ok(a.approach && a.cost <= 30 && a.rate === 0.5);
  assert.equal(decide(v, 'pull', [], 3), null);
});

test('a reserved grapple cannot also pay for Disengage', () => {
  const v = { ...plan, foes: [{ id: 'fire-snake', point: [-5, 0] }] };
  const ordinary = decide(v);
  assert.ok(!ordinary || !ordinary.disengage);
  const quick = decide({ ...v, actorId: 'rogue' });
  assert.ok(quick && quick.disengage);
  assert.deepEqual(decide({ ...v, actorId: 'rogue', bonus: false }), ordinary);
});
