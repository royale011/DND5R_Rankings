import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { cardContract, cardContracts } from '../strength/adventure/card_contracts.mjs';
import { passage } from '../strength/adventure/passage_orders.mjs';
import { feature, extraDice } from '../strength/adventure/passage_rogue.mjs';
import { windows } from '../strength/adventure/passage_windows.mjs';
import { future } from '../strength/adventure/passage_futures.mjs';

test('all 20 cards and four final chapters retain binding weights', () => {
  const spec = JSON.parse(
    readFileSync(new URL('../strength/adventure/passage_targets.json', import.meta.url)),
  );
  const expected = {},
    admitted = [],
    pending = [];
  for (const [id, card] of Object.entries(cardContracts)) {
    for (const lv of card.levels ? Object.keys(card.levels).map(Number) : [null]) {
      const key = lv ? id + '.' + lv : id;
      expected[key] = {};
      for (const { id: part, weight } of cardContract(id, lv).parts) {
        const mode = spec[key][part][2];
        assert.ok(['replay', 'observed', 'review'].includes(mode));
        if (mode === 'replay') admitted.push(key + '.' + part);
        if (mode === 'review') pending.push(key + '.' + part);
        expected[key][part] = [...weight, mode];
      }
    }
  }
  assert.equal(Object.keys(cardContracts).length, 20);
  assert.equal(Object.values(spec).flatMap(Object.values).length, 55);
  assert.deepEqual(spec, expected);
  assert.deepEqual(admitted, ['4D.retreat']);
  assert.deepEqual(pending, ['1B.vent-access', '2B.lanes']);
});

test('local signal, last scheduled miss, patient and 11c stay distinct', () => {
  const room = { room: '13', pillars: Array.from({ length: 3 }, () => ({ humming: true })) };
  assert.equal(passage('base', 2, 'wizard', room, false, true, 2), 'work-and-walk');
  assert.equal(passage('base', 1, 'wizard', room, false, true, 2), 'work-and-listen');
  assert.equal(passage('hold', 3, 'cleric', room, false, false, null), 'exit');
  room.pillars[0].humming = false;
  assert.equal(passage('base', 1, 'wizard', room, false, true, null), 'exit');
  assert.equal(passage('base', 1, 'rogue', { ...room, room: '11c' }, false, true, null), 'body');
  assert.equal(passage('base', 1, 'cleric', room, true, true, null), 'carry');
});

test('feature is once per turn, only on an eligible hit', () => {
  const bonus = feature(22146125, 9);
  const ok = { rogue: true, finesse: true, advantage: true, hit: true, critical: false, round: 1 };
  for (const bad of [
    { rogue: false },
    { finesse: false },
    { hit: false },
    { advantage: false },
    { advantage: false, ally: true, disadvantage: true },
  ])
    assert.deepEqual(bonus({ ...ok, ...bad }), []);
  assert.deepEqual(bonus(ok), [4, 3, 6, 3, 1, 3, 6, 2, 4]);
  assert.deepEqual(bonus(ok), []);
  assert.deepEqual(
    bonus({ ...ok, round: 2, advantage: false, ally: true, critical: true }),
    extraDice(22146125, 2, 18),
  );
  assert.throws(() => feature(1, 10));
});

test('a skipped turn cannot change someone else’s random stream', () => {
  class Tape {
    constructor(x = 1) {
      this.x = x;
    }
  }
  const a = new Tape(),
    b = new Tape(),
    one = windows(71, a),
    two = windows(71, b);
  one(0, 'rogue');
  a.x += 20;
  assert.equal(one(1, 'wizard'), two(1, 'wizard'));
  assert.equal(a.x, b.x);
  assert.throws(() => one(1, 'wizard'));
  assert.notEqual(two(2, 'wizard'), one(2, 'warlock'));
});

test('before the cut use native dice, after it match by actor and round', () => {
  const point = { n: 7, t: 1, id: 'wizard', post: {} };
  const open = (seed, reuse) => {
    const dice = { uniform: () => 0.37 };
    const f = future(301, point, seed, reuse);
    f.enter(dice, 1, 'wizard');
    f.trigger({ ...point, id: 'rogue' });
    assert.equal(dice.uniform(), 0.37);
    f.trigger(point);
    return { dice, f };
  };
  const ref = open(null);
  ref.dice.uniform();
  ref.f.enter(ref.dice, 1, 'rogue');
  ref.dice.uniform();
  const a = open(0, ref.f.close());
  assert.equal(a.dice.uniform(), 0.37);
  assert.notEqual(a.dice.uniform(), 0.37);
  a.f.enter(a.dice, 1, 'rogue');
  assert.equal(a.dice.uniform(), 0.37);
  const b = open(4),
    c = open(4);
  b.dice.uniform();
  b.dice.uniform();
  for (const x of [b, c]) x.f.enter(x.dice, 1, 'rogue');
  assert.equal(b.dice.uniform(), c.dice.uniform());
  const pending = future(1, point, 3);
  assert.throws(() => pending.close());
});
