import assert from 'node:assert/strict';
import test from 'node:test';
import { credit, objectives } from '../strength/adventure/recovery_credit.mjs';
import { pledge } from '../strength/adventure/recovery_pledge.mjs';
import { nearby } from '../strength/adventure/recovery_nearby.mjs';
import { muster } from '../strength/adventure/recovery_muster.mjs';

const crew = ['wizard', 'cleric', 'warlock', 'rogue'];
const escape = {
  patient: 'rogue',
  helper: 'wizard',
  at: 15,
  deliveredAt: 16,
  escapedAt: 17,
  safe: true,
  alive: true,
  cause: 'ransom',
  accepted: true,
  paidBy: 'wizard',
  charge: 'transaction-1',
  cost: 500,
  custodyEnded: true,
};

test('payment and even a door opening do not replace release and arrival', () => {
  assert.ok(credit(crew, escape));
  for (const delta of [
    { cause: 'outside' },
    { accepted: false },
    { paidBy: 'stranger' },
    { charge: null },
    { deliveredAt: 18 },
    { safe: false },
    { cost: -1 },
    { alive: false },
    { custodyEnded: false },
    { patient: 'new' },
  ]) {
    assert.equal(credit(crew, { ...escape, ...delta }), false);
  }
});
test('the original four must actually arrive before the evacuation counts', () => {
  const entered = Object.fromEntries(crew.map((id) => [id, 8]));
  const arrivals = Object.fromEntries(
    crew.map((id) => [id, { ...escape, patient: id, helper: id, cause: 'self', acted: true }]),
  );
  arrivals.rogue = escape;
  const run = (over = {}) => objectives({ crew, entered, arrivals, at: 17, dead: [], ...over }).halfUnits;
  assert.deepEqual(run(), [2, 2]);
  assert.deepEqual(run({ at: 16 }), [1, 2]);
  assert.deepEqual(run({ dead: ['rogue'] }), [1, 1]);
  assert.deepEqual(run({ entered: { rogue: 8 } }), [0, 2]);
  assert.deepEqual(run({ entered: { rogue: 8 }, dead: ['wizard'] }), [0, 0]);
  assert.deepEqual(run({ arrivals: { ...arrivals, rogue: { ...escape, cause: 'outside' } } }), [1, 2]);
  assert.throws(() => run({ entered: { ...entered, unknown: 1 } }));
});
test('pre-existing support is limited by identity, contact, consent, timing and actual remaining funds', () => {
  const request = { member: 'wizard', zone: 'forest', at: 10, amount: 440, consent: true, receipt: 'a12' };
  for (const value of ['stranger', 'town', 'declined']) {
    const p = pledge(value, crew);
    assert.equal(p.request({ ...request, consent: value !== 'declined' }), null);
    assert.equal(p.balance(), 1000);
  }
  const p = pledge('camp', crew);
  for (const x of [{ receipt: null }, { amount: 1001 }, { member: 'other' }, { zone: 'pen6' }, { consent: false }])
    assert.equal(p.request({ ...request, ...x }), null);
  const relation = p.request(request);
  assert.ok(Object.isFrozen(relation));
  const proof = { ...escape, cause: 'ally', helper: relation.helper, relation };
  assert.equal(p.balance(), 560);
  assert.equal(p.request(request), null);
  assert.ok(credit(crew, proof));
  for (const delta of [
    { request: 24 },
    { member: 'other' },
    { helper: 'other' },
    { accepted: false },
    { costSettled: false },
    { fulfilled: false },
    { source: null },
  ])
    assert.equal(credit(crew, { ...proof, relation: { ...relation, ...delta } }), false);
});
test('no second trip from the same failed head count, no ally coordinates', () => {
  const choose = muster('medic'),
    base = { goal: 15, main: 'wait' };
  const view = {
    id: 'cleric',
    phase: 'retreat',
    own: { able: true, bonus: true },
    rescue: {},
    door: { blocked: false },
    foes: [],
    spells: ['Healing Word'],
    allies: crew.map((id) => ({ id, visible: id !== 'rogue' })),
  };
  const at = (point, time) => choose({ ...view, point, at: time }, base, () => {});
  at(70, 25);
  at(20, 31);
  assert.equal(at(15, 37).goal, 15);
  assert.equal(at(15, 43).goal, 25);
  assert.equal(at(25, 49).goal, 15);
  assert.equal(at(15, 55).goal, 15);
});
test('an available rescue action is never replaced with an unachievable pickup', () => {
  const choose = nearby((_v, p) => p);
  const patient = { id: 'wizard', visible: true, down: true, reachable: true, sameZone: true, loadMode: 'drag' };
  const view = {
    id: 'cleric',
    point: 100,
    phase: 'entry',
    own: { able: true },
    rescue: {},
    door: { blocked: false },
    foes: [],
    allies: [patient],
  };
  const idle = { main: 'wait', goal: 100 };
  const offered = { ...idle, bonus: { name: 'Healing Word', target: 'wizard' } };
  const old = (at, p) => choose({ ...view, at }, p, () => {});
  assert.equal(old(6, idle), idle);
  assert.equal(old(12, offered), offered);
  assert.equal(old(18, idle), idle);
  assert.equal(old(24, idle).main, 'lift');
  patient.reachable = false;
  assert.equal(old(30, idle), idle);
});
