import test from 'node:test';
import assert from 'node:assert/strict';
import { changes } from '../strength/adventure/perch_fall.mjs';
import { extraEdges, nodes, cells } from '../strength/adventure/perch_move.mjs';
import { grid } from '../strength/adventure/grid_geometry.mjs';

function fixture(items) {
  const unit = { id: 'rogue', point: [165, 90, 0], hp: 0, prone: true, pc: true, escaped: false },
    turn = { movement: 30, moved: 0 };
  const held = new Map([[unit.id, items]]);
  let owner = unit.id,
    visible = true;
  const h = {
    at: () => nodes[0],
    clock: () => 6,
    member: () => ({ actor: { p: { speed: 30 } } }),
    holder: () => owner,
    held,
    leaseFor: () => turn,
    refresh: () => {},
    operation: (name, ref, impl) => impl,
    action: (name, ref, propose, resolve, apply) => ({ propose, resolve, apply }),
  };
  const room = { by: () => unit, record: () => {}, round: 1, eyes: () => visible };
  const tool = changes(
    h,
    () => room,
    () => unit.id,
  );
  return { unit, held, turn, tool, owner: (v) => (owner = v), visible: (v) => (visible = v) };
}

test('losing consciousness drops only what was still in the hand', () => {
  for (const secured of [false, true]) {
    const c = fixture(secured ? ['tool'] : ['tool', 'B13-gem']);
    const [, drop] = c.tool.adapters,
      ctx = { attempt: { who: 'rogue' }, actionId: 'w3' };
    const decision = drop.world(ctx);
    assert.equal(
      decision.effects.some((k) => k.entityId === 'B13-gem'),
      !secured,
    );
    assert.ok(
      decision.effects.every(
        (k) => k.at === 'B13-entry' && k.fromHolder === 'rogue' && k.toHolder === null,
      ),
    );
    drop.apply(ctx, decision);
    assert.deepEqual(c.held.get('rogue'), []);
    c.unit.hp = 1;
    c.owner(null);
    assert.equal(c.tool.loose('rogue'), !secured);
    c.visible(false);
    assert.equal(c.tool.loose('rogue'), false);
    assert.throws(() => drop.world(ctx));
  }
});
test('regaining HP does not automatically right the Guide', () => {
  const f = fixture([]);
  const [rise] = f.tool.adapters;
  const o = { actorId: 'rogue' },
    event = { ...o, actionId: 'a4', attempt: { feet: 15 } };
  f.unit.hp = 1;
  f.turn.moved = 20;
  assert.deepEqual(rise.propose(o), []);
  f.turn.moved = 0;
  assert.equal(rise.propose(o)[0].feet, 15);
  rise.apply(event);
  assert.equal(f.turn.moved, 15);
  assert.equal(f.unit.prone, false);
  assert.deepEqual(rise.propose(o), []);
  assert.throws(() => rise.apply(event));
});
test('an interrupted move resumes at the same cell, with either adjacent destination available', () => {
  const cut = (name) => {
    const i = nodes.indexOf(name);
    return { point: cells[i], from: nodes[i - 1], to: nodes[i + 1] };
  };
  const extra = extraEdges({ lookup: cut });
  for (const i of [1, 3, 5])
    assert.deepEqual(
      extra.filter((x) => x.from === nodes[i]).map((x) => x.to),
      [nodes[i - 1], nodes[i + 1]],
    );
  assert.throws(() => extraEdges({ lookup: (k) => ({ ...cut(k), point: [160, 95, 0] }) }));
});
test('both paths go round the rock and cost a full turn each way', () => {
  for (const mode of ['square', 'alternating']) {
    for (const path of [cells, [...cells].reverse()]) {
      const cost = grid(mode).walk(path, { blocked: ([x, y]) => x === 160 && y === 95 });
      assert.equal(cost.feet, 30);
      assert.equal(cost.carry, Number(mode === 'alternating'));
    }
  }
});
