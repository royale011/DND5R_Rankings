import test from 'node:test';
import assert from 'node:assert/strict';
import {
  across,
  threshold,
  range,
  duties,
  checkMove,
  path,
  intention,
} from '../strength/adventure/fungi_retreat.mjs';

const actor = (id, x, y, down = false) => ({
  id,
  point: [x, y],
  down,
  dead: false,
  canAct: !down,
  freeHands: 1,
});
const ally = actor('cleric', 0, 5, true);
const v = {
  actorId: 'wizard',
  point: [0, 0],
  own: { hp: 8 },
  allies: [actor('wizard', 0, 0), ally, actor('rogue', 30, 5)],
  foes: [],
};

test('an exit is ten feet past the lip, with room needed beyond breath range', () => {
  assert.equal(threshold([-10, 0]), true);
  assert.equal(across([-10, 0]), false);
  assert.equal(across([-15, 0]), false);
  assert.equal(across([-19.999, 0]), false);
  assert.equal(across([-20, 0]), true);
});
test('both occupied positions have to travel, including the last five feet of a tow', () => {
  const trailing = actor('cleric', 5, 0, true);
  const m = path({ ...v, allies: [v.allies[0], trailing] }, { patient: trailing, feet: 30 });
  assert.equal(m.rest, 0);
  assert.equal(m.paths.length, 2);
  assert.ok(Math.abs(m.feet - 25) < 1e-7);
  for (const p of m.paths) assert.equal(across(p.to), true);
  const partial = path(v, { patient: ally, feet: 15 });
  assert.ok(partial.feet <= 15);
  assert.ok(partial.paths.every((p) => !across(p.to)));
  const far = actor('warlock', 6, 0, true);
  assert.equal(checkMove(v, far, [-10, 0], 10, false), null);
  assert.equal(checkMove(v, ally, [-11, 0], 10, false), null);
  assert.equal(
    checkMove({ ...v, allies: [...v.allies, actor('warlock', -10, 5)] }, ally, [-10, 0], 10, true),
    null
  );
});
test('disengaging does not open a path through the enemy and a patient consumes no reaction', () => {
  const threat = { point: [5, 0] };
  const under = { ...v, foes: [threat] };
  const stop = checkMove(under, ally, [-10, 0], 10, false);
  assert.equal(stop.provoke, true);
  assert.equal(checkMove(under, ally, [-10, 0], 10, true).provoke, false);
  assert.equal(checkMove({ ...v, foes: [{ point: [-5, 0] }] }, ally, [-10, 0], 10, true), null);
  assert.equal(checkMove({ ...v, foes: [{ point: [-5, 5] }] }, ally, [-10, 0], 10, true), null);
  assert.equal(checkMove({ ...v, foes: [{ point: [0, 10] }] }, ally, [-10, 0], 10, false).provoke, false);
  assert.equal(checkMove(v, ally, [NaN, 0], 10, true), null);
});
test('distinct downed teammates get distinct rescuers, with reassignment and no extra hands', () => {
  const b = actor('warlock', 30, 0, true),
    u = { ...v, allies: [...v.allies, b] };
  const plan = duties(u, []);
  assert.equal(plan.size, 2);
  assert.equal(new Set(plan.values()).size, 2);
  assert.equal(plan.get('rogue'), 'warlock');
  assert.equal(plan.get('wizard'), 'cleric');
  assert.equal(duties(u, [['rogue', 'cleric']]).get('wizard'), 'warlock');
  assert.equal(duties(u, [], ['rogue/warlock', 'wizard/warlock']).size, 1);
  const alone = duties({ ...v, allies: [v.allies[0], { ...ally, dead: true }] }, []);
  assert.equal(alone.size, 0);
  const safe = duties({ ...v, allies: [v.allies[0], actor('cleric', -20, 5, true)] }, []);
  assert.equal(safe.size, 0);
});
test('same physical information, same plan without enemy hit points, future dice or grade', () => {
  const f = { name: 'Fire Snake', id: 'fire-snake', point: [24, 0] };
  const x = { ...v, foes: [f], allies: [v.allies[0], v.allies[2]] };
  for (const key of ['hp', 'defenses', 'target', 'order'])
    Object.defineProperty(f, key, {
      get() {
        throw Error(key);
      },
    });
  for (const key of ['seed', 'result', 'score', 'weights', 'future'])
    Object.defineProperty(x, key, {
      get() {
        throw Error(key);
      },
    });
  assert.equal(intention(x, { mode: 'normal', tow: [] }).kind, 'screen');
  assert.equal(intention(x, { mode: 'pull', tow: [] }).kind, 'pull');
  assert.equal(intention(v, { mode: 'cover', tow: [] }).kind, 'reach');
  assert.equal(intention(v, { mode: 'pull', tow: [['wizard', 'cleric']] }).kind, 'carry');
  assert.ok(range([0, 0], [5, 12]) === 13);
});
test('a blocked approach to an ally cannot be a completed rescue', () => {
  const p = path(v, { seek: actor('cleric', 45, 0, true), feet: 30, allowDisengage: true });
  assert.ok(p.feet <= 30 && p.rest >= 10 - 1e-7);
  const blocked = path({ ...v, foes: [{ point: [-5, 0] }] }, { feet: 15, disengaged: true });
  assert.equal(blocked, null);
});
