import assert from 'node:assert/strict';
import test from 'node:test';
import { grid } from '../strength/adventure/grid_geometry.mjs';
import { space } from '../strength/adventure/contest_space.mjs';
import { approach } from '../strength/adventure/vigil_path.mjs';
import {
  canHandle,
  choose,
  gate,
  intent,
  partyGoal,
  pile,
  rejoinOrder,
  unoccupied,
} from '../strength/adventure/vigil_knowledge.mjs';
import { interval } from '../strength/adventure/vigil_sprint.mjs';

const arrival = { kind: 'visitor', point: [160, 90, 0] };
const grip = { kind: 'gem', point: [150, 110, 0] };
const draw = { kind: 'gem', point: [165, 90, 0] };

test('A visitor or a sound does not identify a sapphire', () => {
  for (const fact of [arrival, { ...arrival, event: 'voice' }]) {
    assert.deepEqual(choose('secure', [fact]), { purpose: 'guard', goal: arrival.point });
    assert.deepEqual(intent('suspect', [fact], draw.point), { purpose: 'secure', goal: grip.point });
    assert.equal(canHandle(choose('secure', [fact]), 0, true, true), false);
  }
  assert.deepEqual(choose('secure', []), { purpose: 'listen', goal: null });
  assert.throws(() => choose('oracle', [grip]));
});

test('Losing sight of an item keeps its last observation but not the destination', () => {
  const a = Object.freeze([grip, arrival]);
  for (const mode of ['secure', 'watch', 'stay', 'suspect']) {
    assert.deepEqual(intent(mode, a, [165, 95, 0]), intent(mode, a, [165, 90, 0]));
  }
  assert.deepEqual(intent('secure', a, draw.point), { purpose: 'secure', goal: grip.point });
  assert.deepEqual(intent('oracle', a, draw.point), { purpose: 'secure', goal: draw.point });
  assert.deepEqual(choose('secure', [grip, draw, arrival]).goal, draw.point);
  const plan = choose('secure', [grip]);
  plan.goal[0] = 175;
  assert.equal(grip.point[0], 150);
});

test('Handling requires proximity, observation, purpose, and custody', () => {
  const p = choose('secure', [grip]);
  assert.ok(canHandle(p, 5, true, true));
  for (const input of [
    [10, true, true],
    [5, false, true],
    [5, true, false],
  ])
    assert.ok(!canHandle(p, ...input));
  assert.ok(!canHandle(choose('watch', [grip]), 5, true, true));
  assert.equal(partyGoal({ identification: false, drew: true }), null);
  assert.equal(partyGoal({ identification: true, drew: true }), gate);
  assert.equal(partyGoal({ identification: true, drew: false }), pile);
});

test('The reserve may join across the round boundary, never displacing an earlier tie', () => {
  const order = [
    { role: 'Sablewing', total: 23, index: 0 },
    { role: 'pilot', total: 19, index: 2 },
  ];
  assert.deepEqual(interval(rejoinOrder(order, 17, 3)), {
    first: false,
    nextRound: true,
    dragonNext: true,
  });
  assert.deepEqual(interval(rejoinOrder(order, 20, 3)), {
    first: false,
    nextRound: true,
    dragonNext: true,
  });
  assert.deepEqual(interval(rejoinOrder(order, 16, 3)), {
    first: true,
    nextRound: false,
    dragonNext: true,
  });
  const late = [
    { role: 'pilot', total: 19, index: 2 },
    { role: 'Sablewing', total: 8, index: 0 },
  ];
  assert.deepEqual(interval(rejoinOrder(late, 20, 3)), {
    first: false,
    nextRound: true,
    dragonNext: false,
  });
  assert.deepEqual(interval(rejoinOrder(late, 9, 3)), {
    first: true,
    nextRound: false,
    dragonNext: false,
  });
});

test('Flight prices all diagonals and blocks every cell of an occupied landing', () => {
  for (const mode of ['square', 'alternating']) {
    const r = grid(mode),
      room = space(r),
      dragon = { id: 'Sablewing', point: [140, 55, 40], hp: 195 };
    const route = approach(room, r, dragon, [dragon], grip.point);
    assert.ok(!route.blocked && route.feet <= 80);
    assert.equal(r.walk(route.cells).feet, route.feet);
    assert.ok(room.gap(dragon, grip.point) <= 5);
    const [x, y, z] = dragon.point;
    assert.equal(unoccupied({ foes: [dragon] }, [[x - 5, y + 5, z]]), false);
    assert.equal(unoccupied({ foes: [dragon] }, [[x - 5, y + 5, z + 5]]), true);
    const result = approach({ ...room, valid: () => false }, r, dragon, [dragon], [85, 45, 0]);
    assert.equal(result.blocked, true);
    assert.deepEqual(result.cells, [dragon.point]);
  }
});
