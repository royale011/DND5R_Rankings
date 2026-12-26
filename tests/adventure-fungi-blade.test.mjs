import test from 'node:test';
import assert from 'node:assert/strict';
import { bladeStep } from '../strength/adventure/fungi_blade.mjs';
import { moveOffer, distance, chooseFungiAction } from '../strength/adventure/fungi_policy.mjs';

function room(x) {
  return {
    actorId: 'rogue',
    point: [0, 0],
    canAct: true,
    prone: false,
    main: true,
    movement: 30,
    freeHands: 1,
    vent: { point: [x, 0], condition: 'shattered' },
    commandPreference: 'none',
    spells: [],
    hands: ['Shortbow'],
    weapons: [
      { name: 'Rapier', id: 'Rapier', ready: true, hands: 1, range: 5 },
      {
        name: 'Shortbow',
        id: 'Shortbow',
        ready: false,
        hands: 2,
        range: 80,
        ammunition: { count: 0, onPerson: true },
      },
    ],
    items: [
      { id: 'Rapier', holder: 'rogue', accessible: true, placement: 'stowed' },
      { id: 'Shortbow', holder: 'rogue', placement: 'held' },
    ],
    foes: [{ id: 'fire-snake', point: [x, 0] }],
    allies: [{ id: 'cleric', point: [x - 5, 0], down: true }],
  };
}

test('the last arrow is not a reason to invent a rapier or an empty hand', () => {
  const v = room(35);
  for (const patch of [
    { freeHands: 0 },
    { canAct: false },
    { prone: true },
    { movement: 0 },
    { main: false },
    { items: [] },
    { items: [{ ...v.items[0], holder: 'cleric' }] },
    { items: [{ ...v.items[0], accessible: false }] },
  ])
    assert.equal(bladeStep({ ...v, ...patch }, moveOffer), null);
  for (const ammo of [
    { count: 0, onPerson: false },
    { count: 1, onPerson: true },
    { count: 20, onPerson: true },
  ])
    assert.equal(
      bladeStep({ ...v, weapons: [v.weapons[0], { ...v.weapons[1], ammunition: ammo }] }, moveOffer),
      null
    );
  assert.equal(
    bladeStep(v, () => ({ status: 'unbound' })),
    null
  );
});

test('reach either flank without ending on an ally or paying for a free attack', () => {
  for (const x of [35, 65]) {
    const v = room(x);
    let attack = null;
    for (let turn = 1; turn <= 3 && !attack; turn++) {
      v.movement = 30;
      for (let n = 0; n < 12; n++) {
        const act = chooseFungiAction(v);
        if (act.kind === 'attack') {
          attack = { turn, ...act };
          break;
        }
        assert.equal(act.kind, 'wait');
        const step = bladeStep(v, moveOffer);
        if (!step) break;
        assert.ok(step.cost <= v.movement + 1e-7);
        assert.equal(step.status, 'ready');
        assert.ok(distance(v.allies[0].point, step.to) >= 5 - 1e-7);
        assert.ok(distance(v.foes[0].point, step.to) >= 5 - 1e-7);
        v.point = step.to;
        v.movement -= step.cost;
      }
    }
    assert.equal(attack.item, 'Rapier');
    assert.ok(attack.draw);
    assert.equal(attack.turn, x === 35 ? 2 : 3);
  }
});
