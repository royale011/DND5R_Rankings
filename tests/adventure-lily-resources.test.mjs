import test from 'node:test';
import { eligibleLater } from '../strength/adventure/lily_skills.mjs';
test('A spent pact slot can return after a real rest, but is unavailable before that', () => {
  const p = member('0', [], ['Enhance Ability'], { Warlock: 5 });
  p.stock = 0;
  p.card.pact = [3, 2];
  const t = clock();
  const target = member('1');
  const hand = { slots: [0, 0, 0], hp: 1 };
  assert.equal(eligibleLater(p.card, hand), true);
  assert.equal(eligibleLater({ ...p.card, pact: [0, 0] }, hand), false);
  assert.equal(eligibleLater(p.card, { ...hand, hp: 0 }), false);
  t.alerted = true;
  assert.equal(enhance(t, [p, target], target), false);
  p.stock = 2;
  t.now += 3600;
  assert.equal(enhance(t, [p, target], target), true);
  assert.equal(p.stock, 1);
});
import assert from 'node:assert/strict';
import { active, refresh, guidance, enhance, reacts } from '../strength/adventure/lily_augment.mjs';
import { trial, budget, geometry, available } from '../strength/adventure/lily_roof_access.mjs';

const member = (id, trained = [], offers = [], levels = {}) => ({
  id,
  stock: 2,
  card: { resist: 3, trained, levels, access: Object.fromEntries(offers.map((v) => [v, 3])) },
});
function clock() {
  return {
    now: 0,
    limit: 13000,
    policy: 'cooperate',
    options(a, key) {
      return Object.hasOwn(a.card.access, key) && a.stock > 0 ? [2] : [];
    },
    cast(a, key, min) {
      this.now += 6;
      a.stock--;
      return min;
    },
    roll() {
      return 6;
    },
    note() {},
    power() {
      return 'cure';
    },
  };
}
test('Conditional access follows a particular card; a visible label alone is insufficient', () => {
  const card = { proof: 'one', access: {}, omitted: ['Guidance'] };
  const engine = { actors: { one: { prime: 4, save: [0, 0, 4], known: ['Guidance'] } } };
  const groups = new Map([['1/one', { grants: 'Guidance', modifier: 4 }]]);
  const newcard = refresh(card, 1, groups, engine);
  assert.equal(newcard.access.Guidance, 4);
  assert.equal(card.access.Guidance, undefined);
  assert.throws(() => refresh(card, 2, groups, engine));
  engine.actors.one.known = [];
  assert.throws(() => refresh(card, 1, groups, engine));
});
test('Knowing the form is dangerous, paying for a buff and retaining it are separate', () => {
  const a = member('0', [], ['Enhance Ability'], { Psion: 5 }),
    b = member('1'),
    t = clock();
  assert.equal(enhance(t, [a, b], a), false);
  reacts(t, a, 13);
  assert.equal(a.stock, 2);
  assert.ok(enhance(t, [a, b], a));
  assert.ok(enhance(t, [a, b], a));
  assert.equal(a.stock, 1);
  assert.equal(t.now, 6);
  assert.equal(t.power(), 'cure');
  reacts(t, b, 21);
  assert.ok(active(t, a));
  reacts(t, a, 24);
  assert.ok(!active(t, a));
  t.policy = 'noMaterial';
  assert.ok(enhance(t, [a, b], b));
  t.now += 3600;
  assert.ok(!active(t, b));
  assert.ok(!enhance(t, [a, b], a));
});
test('No stacked advantage or second concentration from the same caster', () => {
  const a = member('0', [], ['Guidance', 'Enhance Ability']);
  const worker = member('1');
  const t = { ...clock(), policy: 'proactive' };
  assert.equal(enhance(t, [a, worker], worker), false);
  const alternate = member('2', [], ['Guidance']);
  assert.ok(!enhance(t, [a, worker, member('3', ['Athletics'])], worker));
  assert.ok(enhance(t, [a, worker, alternate], worker));
  assert.equal(guidance(t, [a, worker, alternate]), alternate);
  assert.equal(a.stock, 1);
  t.now += 3600;
  t.policy = 'noMaterial';
  assert.ok(!enhance(t, [a, worker, alternate], worker));
});
const person = {
  seat: 0,
  cls: 'Wizard',
  hp: 21,
  speed: 30,
  dex: 3,
  sleight: null,
  names: ['Misty Step'],
  learned: ['Misty Step'],
  slots: [2, 1, 0],
  pact: 0,
};
const start = { seed: 27, at: 42, when: 0, people: [person] };
const good = () => 19;
test('Both metrics allow one step toward a visible landing; a remaining obstruction matters', () => {
  assert.equal(geometry('square').reach, 30);
  assert.equal(geometry('alternating').distance, 35);
  assert.equal(geometry('alternating').reach, 30);
  for (const mode of ['square', 'alternating']) {
    const done = trial(start, mode, {}, good);
    assert.equal(done.rank, 2);
    assert.equal(done.knots, 2);
    assert.deepEqual(done.slots, [2, 0, 0]);
    assert.deepEqual(person.slots, [2, 1, 0]);
    assert.ok(
      done.roof < done.met && done.met < done.raised && done.raised < done.safe && done.safe < done.back,
    );
    assert.equal(trial(start, mode, { until: done.safe }, good).back, null);
    assert.equal(trial(start, mode, { until: done.safe - 1 }, good).safe, null);
    assert.equal(trial(start, mode, { height: 35 }, good).method, null);
  }
  assert.equal(trial(start, 'alternating', { closer: false }, good).method, null);
  assert.equal(trial(start, 'square', { closer: false }, good).method, 'Misty Step');
});
test('The trip must work for both people. Getting up there is not enough.', () => {
  for (const deny of [
    { inside: false },
    { seen: false },
    { outside: false },
    { rope: 25 },
    { spare: 7 },
    { coins: 3951 },
    { free: false },
    { retrieved: false },
  ]) {
    const q = trial(start, 'square', deny, good);
    assert.equal(q.method, null);
    assert.equal(q.safe, null);
  }
  const caught = trial(start, 'square', { known: false, inside: false }, good);
  assert.ok(caught.back && !caught.safe && caught.rank === 2);
  assert.equal(trial(start, 'square', { canMeet: false }, good).safe, null);
  assert.equal(trial(start, 'square', { willing: false }, good).raised, null);
  assert.ok(budget(3952, 8).ok && !budget(3951, 8).ok);
  assert.ok(trial(start, 'square', { holds: true }, good).safe);
  const spells = available({ ...person, cls: 'Warlock', pact: 1, slots: [0, 0, 0] }, geometry('square'));
  assert.equal(spells[0].pool, 'pact');
});
test('Different grant types and late discoveries have independent costs', () => {
  const a = {
    ...person,
    cls: 'Warlock',
    learned: [],
    additional: 'Misty Step',
    pact: 0,
    bank: 3,
    slots: [0, 0, 0],
  };
  const s = { ...start, people: [a] };
  assert.equal(trial(s, 'square', {}, good).safe, null);
  const receipt = trial(s, 'square', { banked: true }, good);
  assert.equal(receipt.bankLeft, 2);
  assert.equal(receipt.charge, 1);
  assert.ok(receipt.safe);
  assert.equal(trial(s, 'square', { alliesOnly: true, banked: true }, good).safe, null);
  const fly = { ...person, names: ['Fly'], learned: ['Fly'], slots: [2, 1, 1] };
  assert.equal(trial({ ...s, people: [fly] }, 'square', { height: 35, feather: false }, good).safe, null);
  assert.ok(trial({ ...s, people: [fly] }, 'square', { height: 35 }, good).safe);
});
