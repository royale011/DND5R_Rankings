import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  aim,
  begin,
  comparison,
  estimate,
  finish,
  fuel,
  paid,
  pick,
  settle,
} from '../strength/adventure/lily_aim.mjs';
import { placements } from '../strength/adventure/lily_kitchen.mjs';
const ally = {
  p: { atts: 1, cls: 'Artificer', level: 5 },
  hd: 5,
  prepared: new Set(['Shatter']),
  policy: 0,
  can: () => ['slot', 2],
};
const rule = [2, 3, 8, 1, 0, 'con', 'thunder', true, 3];
test('The price is estimated before resolution, without reading a creature or knowing its HP', () => {
  const actor = { ...ally, p: { ...ally.p, offense: [['Shatter', rule]] } };
  assert.equal(estimate({ test: 'save', average: 10, half: true }, 2, 0), 16.5);
  const alternative = comparison(actor.p, true, [2, 8], null);
  assert.ok(alternative > 0);
  assert.equal(pick(actor, 2, true, false, 15, alternative, 'protect'), null);
  const result = pick(actor, 2, true, false, 15, alternative, 'stove');
  assert.equal(result[1][8], 1);
  assert.equal(rule[8], 3);
  assert.equal(aim('Fireball', rule, 'stove'), null);
  assert.equal(aim('Shatter', rule, 'edge')[8], 2);
  assert.equal(aim('Magic Missile', rule, 'protect'), rule);
  assert.throws(() => aim('Shatter', rule, 'bad'));
});
test('The target count never multiplies a Hit Die or leaves one in the recovery pool', () => {
  const card = { proof: 'proof', levels: { Artificer: 5 }, dice: [8, 8, 8, 8, 8] };
  const a = { ...ally };
  begin(21, [card, { ...card, proof: 'another' }], 'proof');
  assert.equal(
    fuel(a, 1, 'Shatter', 1, 2, () => assert.fail()),
    0,
  );
  assert.equal(
    fuel(a, 0, 'Fireball', 2, 2, () => assert.fail()),
    0,
  );
  paid('Shatter', 0, 2, 2, 'edge');
  assert.equal(
    fuel(a, 0, 'Shatter', 2, 2, () => 5),
    10,
  );
  assert.equal(
    fuel(a, 0, 'Shatter', 2, 2, () => assert.fail()),
    0,
  );
  assert.equal(a.hd, 3);
  const entry = { dice: card.dice.slice() };
  settle(a, card, entry);
  assert.equal(entry.dice.length, 3);
  assert.equal(card.dice.length, 5);
  assert.throws(() => settle(a, card, entry));
  const t = {};
  finish(t);
  assert.equal(t.fuel, 2);
  assert.equal(t.arrived, 2);
  assert.equal(t.focus, 2);
});
test('A protected square changes the legal set, not the radius or iteration limit', () => {
  for (const m of ['square', 'alternating']) {
    const options = (allies, r, npc = [23, 7], inset = 0) =>
      placements(m, allies, [[20, 8]], npc, r, inset).filter((p) => p.targets && !p.protectedCount);
    assert.equal(
      options(
        [
          [22, 7],
          [21, 7],
        ],
        10,
      ).length,
      1,
    );
    assert.equal(
      options(
        [
          [22, 7],
          [20, 7],
        ],
        10,
      ).length,
      0,
    );
    assert.equal(options([[23, 6]], 20).length, 0);
    assert.equal(options([[23, 6]], 20, [24, 7]).length, 1);
    assert.equal(options([[23, 6]], 20, [24, 7], -0.25).length, 0);
  }
});
