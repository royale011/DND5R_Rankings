import test from 'node:test';
import assert from 'node:assert/strict';
import { rangeStep } from '../strength/adventure/fungi_range.mjs';
import { moveOffer, distance, chooseFungiAction } from '../strength/adventure/fungi_policy.mjs';

const spell = { name: 'Sacred Flame', ready: true, eligible: true, range: 60 };
const view = (extra = {}) => ({
  actorId: 'cleric',
  canAct: true,
  main: true,
  movement: 30,
  speed: 30,
  point: [0, 0],
  vent: { point: [65, 0], condition: 'shattered' },
  prone: false,
  allies: [],
  commandPreference: 'none',
  spells: [spell],
  weapons: [],
  foes: [{ id: 'snake', point: [65, 0] }],
  ...extra,
});

test('a stalled caster can move, then cast using the ordinary action check', () => {
  const v = view();
  assert.equal(chooseFungiAction(v).kind, 'wait');
  const q = rangeStep(v, moveOffer);
  assert.deepEqual(q.to, [5, 0]);
  assert.equal(q.cost, 5);
  assert.equal(q.status, 'ready');
  assert.equal(rangeStep({ ...v, point: q.to }, moveOffer), null);
  assert.deepEqual(chooseFungiAction({ ...v, point: q.to, movement: 25 }), {
    kind: 'cast',
    spell: 'Sacred Flame',
    target: 'snake',
    channel: 'main',
    status: 'ready',
  });
});

test('only currently available range, time and movement can justify a step', () => {
  for (const extra of [
    { canAct: false },
    { main: false },
    { prone: true },
    { movement: 4.9 },
    { foes: [] },
    { spells: [{ ...spell, ready: false }] },
    { spells: [{ ...spell, eligible: false }] },
    { spells: [{ ...spell, name: 'Healing Word' }] },
    { foes: [{ id: 'snake', point: [60, 0] }] },
    { foes: [{ id: 'snake', point: [90.01, 0] }] },
  ])
    assert.equal(rangeStep(view(extra), moveOffer), null);
  const v = view({ movement: 5, allies: [{ id: 'rogue', point: [5, 0] }] });
  assert.equal(rangeStep(v, moveOffer), null);
  const around = rangeStep({ ...v, movement: 15 }, moveOffer);
  assert.ok(around.cost <= 15 && distance(around.to, [5, 0]) >= 5 && distance(around.to, [65, 0]) <= 60);
  assert.equal(
    rangeStep(view(), () => ({ status: 'unbound' })),
    null
  );
});

test('an actor cannot see enemy HP, future rolls or time to the cutoff', () => {
  const foe = {
    id: 'snake',
    point: [65, 0],
    get hp() {
      throw Error('private');
    },
  };
  const v = view({ foes: [foe] });
  for (const k of ['round', 'result', 'seed', 'timeLeft'])
    Object.defineProperty(v, k, {
      get() {
        throw Error(k);
      },
    });
  assert.equal(rangeStep(v, moveOffer).cost, 5);
});
