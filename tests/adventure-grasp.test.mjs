import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveCheck, grip, waitFace } from '../strength/adventure/grasp_action.mjs';
import { faces } from '../strength/adventure/reach_contact.mjs';
import { canReact, pairing, schedule, tieRole } from '../strength/adventure/grasp_wait.mjs';
import { formation, decide, sidestep } from '../strength/adventure/grasp_choice.mjs';
import { space } from '../strength/adventure/contest_space.mjs';
import { grid } from '../strength/adventure/grid_geometry.mjs';

test('An improvised Strength check does not turn a natural twenty into an automatic success', () => {
  const basic = resolveCheck(() => 20, -2, false, false, false);
  assert.ok(!basic.passed);
  assert.equal(basic.dc, 19);
  const rolls = [8, 13, 1];
  const better = resolveCheck(() => rolls.shift(), 5, true, false, true);
  assert.ok(better.passed);
  assert.deepEqual([better.first, better.second, better.face, better.die], [8, 13, 13, 1]);
  const kept = resolveCheck(
    (key, n) => {
      assert.equal(key, 'check');
      assert.equal(n, 20);
      return 10;
    },
    9,
    true,
    true,
    true,
  );
  assert.deepEqual([kept.second, kept.die, kept.passed], [null, null, true]);
  const worse = resolveCheck(() => 9, 9, false, true, false);
  assert.equal(worse.passed, false);
});

test('A resistance applies to saves, never to the passenger’s ability check', () => {
  let successes = 0;
  for (let a = 1; a <= 20; a++)
    for (let b = 1; b <= 20; b++) {
      const draws = [a, b];
      const result = resolveCheck(() => draws.shift(), 9, true, false, false);
      successes += Number(result.passed);
    }
  assert.equal(successes, 319);
  const role = 'second';
  for (let i = 1; i < 33; i++) {
    assert.equal(waitFace(i, role, 'Ref'), faces(i, role));
    assert.equal(
      waitFace(i, role, 'Barbarian'),
      Math.max(faces(i, role), faces(i, role + '/advantage')),
    );
  }
});

test('Initiative can wrap but an expired or unseen trigger cannot release', () => {
  const first = [{ role: 'pilot' }, { role: 'Sablewing' }, { role: 'second' }];
  assert.equal(schedule(first).offset, 0);
  assert.equal(schedule([...first].reverse()).offset, 6);
  const h = { trigger: 10, until: 360 };
  assert.ok(canReact(h, 10, 360, true, true, true));
  for (const args of [
    [11, 360, true, true, true],
    [10, 366, true, true, true],
    [10, 360, false, true, true],
    [10, 360, true, false, true],
    [10, 360, true, true, false],
  ])
    assert.ok(!canReact(h, ...args));
});

test('Name changes never select a different passenger or advance the paired roll', () => {
  const pilot = { id: 'warlock', role: 'pilot', pc: true };
  const second = { id: 'wizard', role: 'second', pc: true };
  for (const id of ['cleric', 'wizard', 'a', 'zz']) {
    assert.ok(tieRole(pilot, { ...second, id }, 'pilot') < 0);
    assert.ok(tieRole(pilot, { ...second, id }, 'second') > 0);
  }
  assert.equal(pairing('4/cleric/cleric/insects/save'), '4/wizard/wizard/insects/save');
  assert.equal(pairing('4/warlock/clerical'), '4/warlock/clerical');
});

test('A step is paid, stays in reach and cannot cross a blocked square', () => {
  for (const rule of [grid('square'), grid('alternating')]) {
    const boss = { id: 'Sablewing', point: [145, 100, 5], hp: 195 };
    const pilot = { id: 'warlock', point: [150, 110, 0], pc: true, hp: 42 };
    const mate = { id: 'wizard', point: [155, 110, 0], pc: true, hp: 80 };
    const geometry = space(rule);
    const b = {
      ...geometry,
      rule,
      geometry,
      boss,
      foes: [boss],
      units: [pilot, mate, boss],
      dark: () => false,
      eyes: () => true,
      attached: () => [],
    };
    assert.deepEqual(grip(b, [150, 110, 0]), [150, 105, 5]);
    const movement = { movement: 30, moved: 25 };
    assert.deepEqual(sidestep(b, pilot, mate, movement, true), [150, 115, 0]);
    assert.equal(sidestep(b, pilot, mate, { ...movement, moved: 30 }, true), null);
    assert.equal(sidestep({ ...b, eyes: () => false }, pilot, mate, movement, true), null);
    b.units.push({ point: [150, 115, 0], hp: 1 });
    assert.equal(sidestep(b, pilot, mate, movement, true), null);
  }
});

test('Two parties choose separately. Hidden custody, enemy choices and scores are not inputs', () => {
  const initial = {
    loss: 40,
    pilot: 40,
    backup: false,
    known: true,
    time: 400,
    fit: true,
    canPay: true,
    room: true,
  };
  assert.deepEqual(decide(initial), { careful: false, usual: false, urgent: true });
  assert.ok(decide({ ...initial, backup: true }).usual);
  assert.ok(decide({ ...initial, pilot: 41 }).usual);
  assert.ok(!decide({ ...initial, pilot: 41, canPay: false }).urgent);
  assert.ok(!decide({ ...initial, pilot: 41, backup: true, known: false }).usual);
  for (const extra of ['seed', 'score', 'holder', 'disposition', 'checkResult', 'survivors'])
    assert.throws(() => decide({ ...initial, [extra]: true }));
  const a = { who: 'guest', canGo: true, hp: 62, athletics: 1, portal: false };
  const b = { ...a, who: 'guard', athletics: 7 };
  assert.equal(formation([a, b]), 'guard');
  assert.equal(formation([{ ...a, portal: true }, b]), 'guest');
  assert.equal(formation([{ ...a, athletics: 9 }, b]), 'guest');
  assert.equal(formation([{ ...a, canGo: false, portal: true }, b]), 'guard');
});
