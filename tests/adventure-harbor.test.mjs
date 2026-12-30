import assert from 'node:assert/strict';
import { test } from 'node:test';
import { gems, embark, land, returning, atVillage } from '../strength/adventure/harbor.mjs';
import { guideChecks, face } from '../strength/adventure/harbor_rolls.mjs';
import { sightRange } from '../strength/adventure/harbor_range.mjs';

const holds = (a = 'left', b = 'right') => [
  ...['left', 'right'].map((id) => ({ id, at: 'cove', holder: null })),
  ...gems.map((id, i) => ({ id, at: 'cove', holder: [a, b][i] })),
];
function leave(actorId, t, positions = holds()) {
  const attempt = { to: 'square' },
    ctx = { now: t, startedAt: t, actorId, actionId: actorId, positions, phase: 'begin', attempt };
  const { information } = embark(ctx, 100);
  return {
    ctx,
    event: {
      actorId,
      type: 'begin',
      at: t,
      due: t + 7200,
      startedAt: t,
      actionId: actorId,
      adapterId: 'journey',
      declaration: attempt,
      information,
    },
    active: { actorId, id: actorId, due: t + 7200 },
  };
}
test('each loaded original item needs its own actual carrier before the cutoff', () => {
  const a = leave('left', 94),
    b = leave('right', 99);
  const events = [a.event, b.event],
    active = [a.active, b.active];
  assert.deepEqual(returning(events, 100, active, holds()), new Set(['left', 'right']));
  assert.equal(returning(events, 100, [b.active], holds()), null);
  assert.equal(returning([a.event], 100, active, holds()), null);
  assert.equal(returning(events, 100, active, holds('left', 'left')), null);
  assert.equal(
    returning([...events, { actionId: 'left', type: 'interruption' }], 100, active, holds()),
    null,
  );
  assert.throws(() => leave('right', 100));
  assert.throws(() => leave('right', 101));
  const c = leave('left', 99, holds('left', 'left'));
  assert.deepEqual(returning([c.event], 100, [c.active], holds('left', 'left')), new Set(['left']));
  const mixed = [{ ...a.event, at: 90, startedAt: 90 }, b.event];
  assert.equal(returning(mixed, 100, active, holds('right', 'left')), null);
});
test('completion rechecks actual custody, origin, action and arrival time', () => {
  const x = leave('left', 99);
  const ctx = { ...x.ctx, phase: 'resolve', now: 7299 };
  assert.equal(land(ctx, [x.event], 100)[0].subject, 'B6-gem');
  assert.deepEqual(land({ ...ctx, positions: holds('right', 'left') }, [x.event], 100), []);
  assert.deepEqual(land({ ...ctx, attempt: { to: 'rest-stop' } }, [x.event], 100), []);
  assert.throws(() => land({ ...ctx, actionId: 'unstarted' }, [x.event], 100));
  assert.throws(() => land({ ...ctx, now: 7298 }, [x.event], 100));
});
test('nothing in the return phase grants a second trip or another rest', () => {
  for (const adapterId of [
    'short-rest',
    'morning-rest',
    'cast:Dimension Door',
    'journey',
    'take',
    'rally',
    'guide-eye',
  ])
    assert.equal(atVillage('square', { adapterId, to: 'cove' }), false);
  assert.equal(atVillage('cove', { adapterId: 'install', item: 'B6-gem' }), false);
  assert.equal(atVillage('square', { adapterId: 'move', to: 'vane' }), true);
  assert.equal(atVillage('vane', { adapterId: 'install', item: 'other' }), false);
  assert.equal(atVillage('vane', { adapterId: 'install', item: 'B13-gem' }), true);
});
test('the next die is keyed to the current task, independent of earlier jobs', () => {
  const a = guideChecks(7654109),
    b = guideChecks(7654109);
  assert.deepEqual(a('cove', 'Stealth', false), [4]);
  assert.deepEqual(a('cove', 'Stealth', false), [15]);
  assert.deepEqual(a('B5-lock', 'Tools', false), b('B5-lock', 'Tools', false));
  a('B5-lock', 'Tools', false);
  assert.deepEqual(a('B6-door', 'Tools', false), b('B6-door', 'Tools', false));
  assert.equal(face(7654109, 'B6-door', 'Tools', 2, 0), b('B6-door', 'Tools', false)[0]);
  assert.throws(() => a('B13-hoard', 'Tools', false));
});
test('separate horizontal footprint, altitude and diagonal counting', () => {
  const target = [155, 100, 0],
    perch = [100, 50, 40];
  assert.equal(sightRange(target, perch, 'center'), Math.hypot(55, 50, 40));
  assert.equal(sightRange(target, perch, 'edge'), Math.hypot(50, 45, 40));
  assert.equal(sightRange(target, perch, 'square'), 50);
  assert.equal(sightRange(target, perch, 'alternating'), 70);
  assert.equal(sightRange([100, 50, 0], perch, 'square'), 40);
  assert.throws(() => sightRange(target, perch, 'unknown'));
});

import { origin, withVision, feature } from '../strength/adventure/harbor_vision.mjs';
test('visions uses a selected invocation, an actual hand and components, never a slot grant', () => {
  const choice = {
    name: feature,
    sourceRef: { sourceId: 'XPHB:5etools-src/data/optionalfeatures.json#/optionalfeature/224' },
    acquiredAt: 9,
    usesPositions: 1,
    witnessedAtLevel: 10,
  };
  const sel = {
    identity: 'Warlock',
    level: 10,
    tome: {
      invocations: {
        recordId: 'paid',
        known: [choice, ...Array(6).fill({ name: 'other' })],
        capacity: 7,
        unresolvedPositions: 0,
      },
    },
  };
  const actor = {
    con: null,
    hp: 62,
    slots: [0, 0, 0, 0, 2],
    p: { cls: 'Warlock', level: 10, adventureActorId: 'a' },
  };
  const inventory = { allows: () => material };
  const index = {
    print: () => ({ sourceId: 'XPHB:5etools-src/data/spells/spells-xphb.json#/spell/12' }),
    describe: () => ({
      rules: { level: 4, baseTime: { number: 1, unit: 'action' } },
      components: { verbal: true, somatic: true, materials: [{ minCp: 0 }] },
    }),
  };
  const catalog = { verifySource: (r) => assert.ok(r.sourceId) };
  let hand = true,
    material = false,
    verbal = true;
  const base = {
    snapshot: () => ({
      state: { inventory: { canSpeak: verbal, freeHand: hand }, slots: [...actor.slots] },
      version: 2,
    }),
    enumerate: () => [],
    commit: () => false,
  };
  const grant = origin(sel, index);
  assert.equal(origin({ identity: 'Warlock' }, index), null);
  assert.throws(() => origin({ ...sel, level: 8 }, index));
  const io = withVision(base, { sel, actor, index, catalog, inventory, id: 'a' });
  const request = {
    actorId: 'a',
    claim: { spell: 'Arcane Eye', route: 'invocation-eye', rank: 4, grantId: grant.grantId },
  };
  const get = () => io.enumerate(request, base.snapshot());
  assert.equal(get().length, 0);
  material = true;
  hand = false;
  assert.equal(get().length, 0);
  hand = true;
  verbal = false;
  assert.equal(get().length, 0);
  verbal = true;
  assert.equal(io.enumerate({ ...request, actorId: 'b' }, base.snapshot()).length, 0);
  assert.equal(
    io.enumerate({ ...request, claim: { ...request.claim, rank: 5 } }, base.snapshot()).length,
    0,
  );
  const [q] = get();
  assert.equal(q.cost.slotRank, null);
  const ticket = { ...q, phase: 'start', expectedVersion: 2, actionId: 't1' };
  assert.equal(io.commit(request, { ...ticket, expectedVersion: 1 }), false);
  material = false;
  assert.equal(io.commit(request, ticket), false);
  material = true;
  assert.equal(io.commit(request, ticket), true);
  assert.equal(actor.con, 'Arcane Eye');
  assert.deepEqual(actor.slots, [0, 0, 0, 0, 2]);
  assert.equal(get().length, 0);
  actor.con = null;
  assert.equal(io.commit(request, ticket), false);
  assert.equal(io.commit(request, { ...ticket, actionId: 't2' }), true);
});
