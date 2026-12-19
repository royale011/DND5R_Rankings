import test from 'node:test';
import assert from 'node:assert/strict';
import { grid } from '../strength/adventure/grid_geometry.mjs';
import { notify, investigate } from '../strength/adventure/treasury_response.mjs';
import { vault, west, cost, route, segment } from '../strength/adventure/treasury_floor.mjs';
import { verifyGround } from '../strength/adventure/treasury_approach.mjs';
import { sample } from '../strength/adventure/treasury_return.mjs';

const click = (id) => [id, 0, false, true];
function events() {
  return {
    contacts: [
      { key: 'pick', at: 6, senses: [click('one'), click('two')] },
      { key: 'swing', at: 18, senses: [click('third'), click('two'), click('one')] },
    ],
    looks: [{ cue: { feature: 'lock', key: 'pick', at: 6 }, at: 12, result: false }],
  };
}

test('a second independent cue must actually reach each assigned listener', () => {
  const log = events();
  assert.deepEqual(notify(log).eligible, ['two', 'one']);
  log.contacts[1].senses = [click('third')];
  assert.equal(notify(log), null);
  for (const mutate of [
    (e) => (e.alarm = true),
    (e) => (e.looks[0].at = 24),
    (e) => (e.looks[0].result = true),
    (e) => (e.contacts[1].at = 6),
    (e) => (e.looks = []),
  ]) {
    const q = events();
    mutate(q);
    assert.equal(notify(q), null);
  }
});
test('the guard walks to the sound, can search once and leaves without a lead', () => {
  const guards = [
    { id: 'two', passive: 14, point: [270, 265, 0] },
    { id: 'one', passive: 11, point: [260, 265, 0] },
  ];
  const visit = investigate({
    mode: { floor: 'around', speed: 'walk', delay: 0, staff: 'one' },
    guards,
    rule: grid(),
    seed: 313,
  });
  visit.offer(events());
  for (let at = 24; at <= 78; at += 6)
    visit.begin({ at, dc: 15, point: [315, 230, 0], magic: true }, null);
  const t = visit.report();
  assert.deepEqual(
    t.assignments.map((o) => [o.id, o.state]),
    [['two', 'home']],
  );
  assert.ok(t.turns.every((v) => v.feet <= 30 && v.id === 'two'));
  const seen = t.turns.filter((row) => row.action === 'search');
  assert.equal(seen.length, 1);
  assert.deepEqual(seen[0].check.dice, []);
  assert.deepEqual(guards[0].point, [270, 265, 0]);
});
test('Dash spends the action and arriving late never hears an earlier step', () => {
  const visit = investigate({
    mode: { floor: 'clear', speed: 'rush', delay: 0, staff: 'one' },
    guards: [{ id: 'two', point: [270, 265, 0], passive: 20 }],
    rule: grid(),
    seed: 313,
  });
  visit.offer(events());
  const actor = { dc: 15, point: [315, 230, 0], magic: true };
  visit.begin({ ...actor, at: 24 }, null);
  visit.begin(
    { ...actor, at: 30 },
    { key: 'step', at: 24, point: actor.point, senses: [click('other')], audible: 60 },
  );
  const [first, next] = visit.report().turns;
  assert.equal(first.action, 'dash');
  assert.equal(first.check, undefined);
  assert.deepEqual(first.cells.at(-1), vault);
  assert.deepEqual(next.check.dice, []);
  assert.equal(next.check.found, false);
});
test('allies may be crossed but cannot share the stopping square', () => {
  for (const mode of ['square', 'alternating']) {
    const rule = grid(mode);
    const a = route(rule, west, vault, { floor: 'around' });
    const h = segment(rule, a, 30, 'around', []);
    const avoid = h.cells.at(-1);
    assert.ok(segment(rule, a, 30, 'around', [avoid]).feet < h.feet);
    assert.ok(segment(rule, a, 60, 'around', [avoid]).feet > h.feet);
    assert.equal(route(rule, vault, west, { guide: true, occupied: [west] }), null);
    assert.equal(cost(rule, [265, 240, 0], [270, 240, 0], 0, 'around'), null);
    assert.equal(cost(rule, [265, 240, 0], [270, 240, 0], 0, 'climb').feet, 10);
    assert.throws(() =>
      verifyGround(rule, [
        [200, 330, 0],
        [200, 325, 0],
      ]),
    );
    verifyGround(rule, [
      [190, 285, 0],
      [190, 280, 0],
    ]);
  }
});
test('the Bard who inspected the first gem remembers it after separating', () => {
  const facts = new Map([['warlock', { actionId: 'a98', facts: ['blue sapphire eyes'] }]]);
  let who = 'rogue',
    where = 'cove';
  const x = sample(
    {
      at: (id) => (id === 'warlock' ? where : 'cove'),
      holder: () => who,
      able: () => true,
      channelFree: () => true,
      clock: () => 174,
      action: (name, source, offer, resolve, apply) => ({ offer, resolve, apply }),
    },
    facts,
  );
  const ctx = { actorId: 'warlock', actionId: 'a120' };
  assert.deepEqual(x.action.offer(ctx), []);
  who = 'cleric';
  assert.deepEqual(x.action.offer(ctx), [{}]);
  x.action.apply(ctx, x.action.resolve(ctx));
  where = 'B13-entry';
  assert.equal(x.by('warlock'), true);
  assert.equal(x.by('wizard'), false);
  assert.equal(x.read().from, 'a98');
  assert.deepEqual(x.action.offer(ctx), []);
});
