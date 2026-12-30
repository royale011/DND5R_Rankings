import assert from 'node:assert/strict';
import test from 'node:test';
import { prepareDoor, attackDoor } from '../strength/adventure/lily_breach.mjs';

const arms = {
  Barbarian: { type: 'S', name: 'Greataxe', sides: 12, ability: 0, count: 2 },
  Rogue: { type: 'P', name: 'Shortsword', sides: 6, ability: 1, count: 1 },
};
const actors = ['Barbarian', 'Rogue', 'Rogue'].map((name, i) => ({
  id: String(i),
  hp: 31,
  card: { stat: i ? [0, 4] : [4, 1], levels: { [name]: 5 } },
}));
const blank = () => ({
  now: 30,
  present: actors,
  forecast: {
    declare() {
      return null;
    },
  },
});
function loaded(...dice) {
  return (seed, size) => {
    const n = dice.shift();
    assert.ok(n >= 1 && n <= size);
    return n;
  };
}
test('No unearned attack or simultaneous second action', () => {
  const session = blank();
  for (const option of ['checks', 'pair', 'alone', 'switch', 'narrow', 'wood', 'trained']) {
    const silent = prepareDoor(option, actors, arms, false);
    assert.equal(attackDoor(session, silent, 1, 14, loaded()), null);
  }
  const swap = prepareDoor('switch', actors, arms, true);
  assert.equal(attackDoor(session, swap, 1, 14, loaded()), null);
  assert.equal(attackDoor(session, swap, 2, 14, loaded(7, 8, 2, 1)), false);
  assert.equal(swap.hp, 12);
  assert.equal(swap.blows, 3);
  assert.equal(attackDoor(session, swap, 3, 14, loaded(12, 8)), true);
  assert.equal(swap.blows, 4);
  assert.equal(swap.rounds, 2);
  assert.throws(() => attackDoor(session, swap, 4, 14, loaded()));
});
test('Damage and a critical hit spend only the available swings', () => {
  const solo = prepareDoor('alone', actors, arms, true);
  const session = blank();
  assert.equal(attackDoor(session, solo, 1, 20, loaded(20, 7, 6, 1)), false);
  assert.equal(solo.hp, 1);
  assert.equal(solo.critical, 1);
  assert.equal(attackDoor(session, solo, 2, 20, loaded(19, 1)), true);
  assert.equal(solo.blows, 3);
  assert.equal(solo.own, 3);
});
test('No missing weapon, downed worker, or invented extra attack', () => {
  const others = actors.map((a, i) => (i ? a : { ...a, hp: 0 }));
  for (const k of ['trained', 'wood'])
    assert.equal(prepareDoor(k, others, arms, true).crew.length, 0);
  const fresh = prepareDoor('pair', others, arms, true);
  assert.equal(attackDoor(blank(), fresh, 1, 22, loaded(9, 1, 10, 2)), false);
  assert.equal(fresh.blows, 2);
  assert.equal(fresh.own, 0);
  assert.equal(fresh.hp, 7);
  assert.throws(() => prepareDoor('pair', others, {}, true));
});
test('Declare before the first attack die, using actual earlier information', () => {
  const c = blank(),
    seen = [];
  c.forecast.declare = (a) => {
    assert.ok(a.ready && a.canSee && a.tag === 'T13-strike');
    seen.push(a.id);
    return 20;
  };
  const q = prepareDoor('pair', actors, arms, true);
  assert.equal(attackDoor(c, q, 1, 12, loaded(12, 2)), true);
  assert.deepEqual(seen, ['0']);
  assert.equal(q.substituted, 1);
  assert.equal(q.blows, 1);
  assert.equal(q.hits, 1);
});
