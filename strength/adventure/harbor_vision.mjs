// Specific, previously selected XPHB invocation. No ordinary preparation,
// book ritual, no cost-free material, no extra cast through another actor.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';

export const feature = 'Visions of Distant Realms';
const spell = 'Arcane Eye',
  route = 'invocation-eye';
const vision = (sel) => sel.tome?.invocations.known.find((v) => v.name === feature);
export function origin(sel, index) {
  const choice = vision(sel);
  if (!choice) return null;
  const record = sel.tome.invocations,
    ref = choice.sourceRef,
    printRef = index.print(spell);
  assert.ok(
    sel.identity === 'Warlock' &&
      sel.level === 10 &&
      record.unresolvedPositions === 0 &&
      record.known.length === record.capacity &&
      record.capacity === 7,
  );
  assert.ok(choice.acquiredAt === 9 && choice.usesPositions === 1 && choice.witnessedAtLevel === 10);
  assert.equal(ref.sourceId, 'XPHB:5etools-src/data/optionalfeatures.json#/optionalfeature/224');
  assert.equal(printRef.sourceId, 'XPHB:5etools-src/data/spells/spells-xphb.json#/spell/12');
  return {
    resource: spell,
    sourceRef: ref,
    printRef,
    grantId: record.recordId + '/' + route,
    basis: feature,
    handler: route,
    families: [route],
  };
}

// Authorization is attached only to this selected Warlock. Native Session
// commits a Magic action; own turns, concentration and all movements are
// still those of the same actor. No 4th-level slot is minted.
export function withVision(base, { sel, actor, index, catalog, inventory, id }) {
  const grant = origin(sel, index);
  if (!grant) return base;
  assert.equal(id, actor.p.adventureActorId);
  assert.equal(actor.p.cls, 'Warlock');
  assert.equal(actor.p.level, 10);
  catalog.verifySource(grant.sourceRef);
  catalog.verifySource(grant.printRef);
  const descriptor = index.describe(grant.printRef, 'slot');
  const c = descriptor.components;
  assert.equal(descriptor.rules.level, 4);
  assert.ok(
    c.verbal &&
      c.somatic &&
      c.materials.length === 1 &&
      !c.materials[0].consumed &&
      c.materials[0].minCp === 0,
  );
  assert.deepEqual(descriptor.rules.baseTime, { number: 1, unit: 'action' });
  const isOurs = (request) => request.claim?.grantId === grant.grantId;
  const path = JSON.stringify([id, grant.grantId]);
  const redeemed = new Set();
  function enumerate(request, snapshot) {
    if (!isOurs(request)) return base.enumerate(request, snapshot);
    const state = base.snapshot(),
      claim = request.claim;
    if (
      request.actorId !== id ||
      claim.spell !== spell ||
      claim.route !== route ||
      claim.rank !== 4 ||
      state.version !== snapshot?.version ||
      state.state.incapacitated ||
      actor.hp <= 0 ||
      actor.dead ||
      actor.rageOn ||
      actor.con ||
      !state.state.inventory.canSpeak ||
      !state.state.inventory.freeHand ||
      !inventory.allows(spell, c, grant, claim)
    )
      return [];
    return [
      {
        path,
        cost: {
          spell,
          route,
          rank: 4,
          slotRank: null,
          grantId: grant.grantId,
          sourceRef: grant.sourceRef,
          printRef: grant.printRef,
          channel: 'main',
          duration: 6,
          components: c,
        },
      },
    ];
  }
  function commit(request, ticket) {
    if (!isOurs(request)) return base.commit(request, ticket);
    const before = base.snapshot();
    if (
      typeof ticket?.actionId !== 'string' ||
      !ticket.actionId ||
      ticket.phase !== 'start' ||
      ticket.expectedVersion !== before.version ||
      redeemed.has(ticket.actionId) ||
      !enumerate(request, before).some((q) => q.path === ticket.path && same(q.cost, ticket.cost))
    )
      return false;
    redeemed.add(ticket.actionId);
    actor.con = spell;
    assert.deepEqual(actor.slots, before.state.slots);
    return true;
  }
  return { ...base, enumerate, commit };
}
