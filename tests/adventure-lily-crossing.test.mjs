import test from 'node:test';
import assert from 'node:assert/strict';
import { walking, force, supplies, finish } from '../strength/adventure/lily_walkout.mjs';
const sheet = (score, help = 0, guide = 0, wind = 0, level = 0) => [
  38,
  score,
  help,
  guide,
  wind,
  +!!wind,
  level ? 3 : 0,
  level,
  0,
  0,
  30,
  3,
  0,
  0,
  0,
  0,
];
const crew = (...xs) => xs.concat(Array(4 - xs.length).fill(null));
test('The lit visitor and the priest must each come through the broken glass', () => {
  for (const mode of ['square', 'alternating'])
    for (const steps of [20, 30, 40]) {
      const t = walking(mode, steps);
      const covered = walking(mode, steps, true);
      assert.ok(covered.meet < t.meet);
      assert.equal(covered.escort, t.escort);
      assert.equal(
        t.legs.grounds.reduce((s, z) => s + z, 0),
        mode === 'square' ? 120 : 125,
      );
      const q = { light: true, clear: true, contact: true, willing: true };
      const pay = { opened: true, seconds: 12 };
      const x = finish(t, 800, pay, q);
      assert.ok(800 < x.atDoor && x.atDoor < x.open && x.open < x.met && x.met < x.safe);
      assert.equal(finish(t, 800, pay, { ...q, deadline: x.safe }).safe, x.safe);
      assert.equal(finish(t, 800, pay, { ...q, deadline: x.safe - 1 }).safe, null);
      for (const k in q) assert.equal(finish(t, 800, pay, { ...q, [k]: false }).safe, null);
      assert.equal(finish(t, 800, { opened: false }, q).safe, null);
    }
});
test('Inventory is not restored on demand', () => {
  const budget = { coins: 4000, held: false, retrieved: true, spare: 2, fire: true };
  assert.deepEqual(supplies(budget), { paid: 51, ready: true, canLeave: true });
  for (const c of [{ coins: 3850 }, { retrieved: false }, { spare: 1 }, { fire: false }])
    assert.ok(!supplies({ ...budget, ...c }).ready);
  assert.equal(supplies({ ...budget, held: true }).paid, 0);
});
test('No natural twenty bonus, no dead helper, no re-rolling success', () => {
  const all = (_, tag, id, t, n) => n;
  const alone = crew(sheet(-1));
  const check = force(alone, 0, 5, { draw: all });
  assert.ok(!check.possible && !check.opened);
  const volunteer = force(alone, 0, 5, { guest: true, draw: all });
  assert.ok(volunteer.local && volunteer.opened);
  assert.equal(volunteer.seconds, 72);
  assert.equal(volunteer.actor, 4);
  const self = force(crew(sheet(-1, 0, 1)), 0, 5, { draw: all });
  assert.ok(self.opened && self.tries === 1 && self.casts === 1 && self.seconds === 12);
  const assisted = force(crew(sheet(0), sheet(-1, 1, 1)), 0, 5, { draw: all });
  assert.equal(assisted.seconds, 12);
  assert.equal(assisted.helped, 1);
  const other = force(crew(sheet(-1), sheet(-1, 1), sheet(-1, 0, 1)), 0, 5, { draw: all });
  assert.equal(other.seconds, 6);
  assert.equal(other.tries, 1);
  assert.equal(other.helped, 1);
  assert.throws(() => force(crew([0, ...sheet(0).slice(1)]), 0, 5));
});
test('A one-minute effect costs another cast and a failed tactical attempt preserves the charge', () => {
  const draws = (_, tag, id, t, n) => (t < 9 ? 1 : n);
  const o = force(crew(sheet(-1, 0, 1)), 0, 42, { draw: draws });
  assert.equal(o.casts, 2);
  assert.equal(o.tries, 10);
  assert.equal(o.seconds, 72);
  const f = force(crew(sheet(-1, 0, 0, 1)), 0, 42, { spend: true, draw: draws });
  assert.equal(f.wind, 1);
  assert.equal(f.mind, 10);
  const s = force(crew(sheet(-1), sheet(-1, 0, 0, 0, 5)), 0, 42, { spend: true, draw: () => 1 });
  assert.equal(s.given, 1);
  assert.equal(s.used, 1);
  assert.ok(!s.opened);
});
