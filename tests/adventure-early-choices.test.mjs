// Distinct assignment and resource tests. No hidden score, HP or later die goes to a controller.
import assert from 'node:assert/strict';
import * as delta from '../tools/adventure_branches/choice.mjs';

const hero = { id: 'cleric', actor: { slots: [1] } };
const view = { spells: ['Healing Word'], own: { bonus: true }, at: 20 };
const actors = ['a', 'b', 'c', 'town'].map((id) => ({ id, civil: id === 'town' }));
const choose = (order, available, options) =>
  options.filter((r) => r.id !== (order === 'residents' ? 'c' : 'town')).map((r) => r.id);
delta.begin('parent', 11);
assert.equal(delta.shapeAid('party', hero, view, actors, choose), 'party');
const observed = delta.close();
assert.equal(observed.first.team, 0);
assert.deepEqual(observed.paid, []);
delta.begin('team', 11);
assert.equal(delta.shapeAid('party', hero, view, actors, choose), 'residents');
assert.equal(delta.shapeAid('party', hero, { ...view, spells: [] }, actors, choose), 'party');
hero.actor.slots[0] = 0;
assert.equal(delta.shapeAid('party', hero, view, actors, choose), 'party');
assert.equal(delta.close().tests.length, 1);

const grant = (a, n) => {
  const paid = Math.min(n, 20 - a.hp);
  a.hp += paid;
  return paid;
};
for (const level of [5, 9]) {
  delta.begin('fixed', 12);
  const me = { hp: 3, p: { level } },
    other = { hp: 7 };
  assert.equal(delta.restore(grant, 'cleric', 'ally', me, other, 2, 10, 4), 13);
  assert.equal(me.hp, level === 5 ? 3 : 7);
  const before = me.hp;
  assert.equal(delta.restore(grant, 'cleric', 'cleric', me, me, 1, 4, 10), 7);
  assert.equal(me.hp, before + 7);
  assert.equal(delta.restore(grant, 'cleric', 'ally', me, other, 1, 4, 16), 0);
  assert.equal(me.hp, before + 7);
  assert.equal(delta.close().paid.length, 3);
}
const first = { rank: 1, target: 'mage', route: 'slot' },
  second = { ...first, rank: 2 };
const own = { now: 7, own: { state: { slots: [1, 1] } } };
delta.begin('team', 78);
assert.equal(delta.conserve(own, second, first), second);
own.own.state.slots[0] = 2;
assert.equal(delta.conserve(own, second, null), second);
assert.equal(delta.conserve(own, second, first), first);
assert.throws(() => delta.conserve(own, second, { ...first, target: 'another' }));
assert.equal(delta.close().tests.length, 1);

const party = {
  now: () => 3630,
  knowsRoad: (id) => id === 'warlock',
  view: () => ({ observation: { visible: { local: { own: { able: true } } } } }),
};
delta.begin('team', 43, 1);
assert.equal(delta.post(party, 'rotate'), 'rotate');
party.knowsRoad = () => true;
assert.equal(delta.post(party, 'rotate'), 'posts');
const scout = {
  id: 'warlock',
  at: 10104,
  own: { able: true, bonus: true },
  allies: [
    { id: 'a', visible: false, down: true, distance: 5 },
    { id: 'b', visible: true, down: true, distance: 65 },
  ],
};
const q = { kind: 'attack', bonus: { name: 'Hex' } };
assert.equal(delta.light(scout, q), q);
scout.allies[1].distance = 60;
assert.equal(delta.light(scout, q).bonus.target, 'b');
const caster = { id: 'warlock', actor: { p: { stat: [0, 0, 0, 0, 0, 5], level: 11 } } };
const ally = { id: 'b', actor: { hp: 0 } };
delta.payLight(
  (r, n, ref, fn, k) => {
    assert.equal(k, 'bonus');
    fn();
  },
  grant,
  caster,
  ally,
  true,
  'conditional',
  10104,
);
assert(ally.actor.hp > 0 && ally.actor.hp <= 6);
assert.equal(delta.light(scout, q), q);
assert.equal(delta.close().remaining, 0);

const make = (id, mod, low) => ({
  id,
  actor: { hp: 10, p: { mod: { Persuasion: mod }, floor: { Persuasion: low }, adv: {} } },
});
const talk = { party: { actors: [make('warlock', 11, 1), make('rogue', 6, 10)] } };
for (const [n, die] of [
  [0, 8],
  [1, 1],
  [1, 7],
]) {
  delta.begin('team', 21, n, die);
  const who = delta.speaker(talk, 0);
  assert.equal(who, n ? 'rogue' : 'warlock');
  assert.equal(delta.knack(who, 22, true, 6, die), 0);
  const extra = delta.knack(who, 16, false, 6, die);
  assert.equal(extra, n ? die : 0);
  delta.payKnack(6, 16 + extra >= 20, extra);
  assert.equal(delta.close().remaining, n - Number(16 + extra >= 20));
}
console.log('Early assignment, reserve, visibility and spending controls passed');
