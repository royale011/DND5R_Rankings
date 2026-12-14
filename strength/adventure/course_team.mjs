// Tell the table which leg is feasible before rest. A later action must still
// obtain and pay a fresh quote at the right location.
import assert from 'node:assert/strict';

export function canScout(member) {
  const name = 'Arcane Eye';
  const snap = member.io.snapshot();
  if (!snap.state.prepared.includes(name) || member.actor.con) return false;
  return member.sourceInventory.some(
    (g) =>
      g.resource === name &&
      g.families?.includes('slot') &&
      g.printRef?.path === '5etools-src/data/spells/spells-xphb.json' &&
      g.printRef.pointer === '/spell/12' &&
      member.io
        .enumerate({ actorId: member.id, claim: { spell: name, grantId: g.grantId, route: 'slot' } }, snap)
        .some((q) => q.cost.duration === 6 && q.cost.channel === 'main' && q.cost.rank >= 4),
  );
}

export function verifyTeam(game, world, day) {
  const seat = game.party.actors.find((m) => m.id === 'warlock');
  const decision = day.plans.find((n) => n.zone === 'square');
  assert.ok(decision && decision.id === seat.id && decision.offer === null);
  const all = seat.actor.p.slots;
  const capacity = all.slice(3).reduce((a, b) => a + b, 0);
  assert.equal(decision.scout, seat.actor.prepared.has('Arcane Eye') && capacity > 0);
  assert.equal(decision.conditional, seat.actor.prepared.has('Dimension Door') && capacity >= 2);
  if (decision.scout && decision.conditional) assert.ok(capacity >= 3);
  const prep = day.scout.periods.find((p) => p.window === 'short-rest');
  if (prep) assert.ok(prep.at > decision.at);
  const who = decision.scout ? 'warlock' : 'wizard';
  const listener = who === 'wizard' ? 'warlock' : 'wizard';
  if (day.eye.course) assert.equal(day.eye.course.actor, who);
  if (day.relay) assert.ok(day.relay.recipient === listener && day.relay.actor === who);
  assert.equal(seat.selection, game.binding.growth[world.subject].profileRef);
  return {
    who,
    listener,
    reference: seat.selection,
    identity: seat.identity,
    subject: world.subject,
    scout: decision.scout,
    transfer: decision.conditional,
    at: decision.at,
    slots: [...all],
  };
}
