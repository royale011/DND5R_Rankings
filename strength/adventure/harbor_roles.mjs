// The four stable seat IDs retain turn tie order. Never infer a class from an ID.
import assert from 'node:assert/strict';
export function checkCrew({ game, world, policy, r, events, actions, prep }) {
  const by = (id) => game.party.actors.find((m) => m.id === id);
  const guard = by('cleric'),
    guide = by('rogue'),
    guest = by('wizard'),
    peer = by('warlock');
  assert.equal(guard.identity, 'Guard');
  assert.equal(guide.identity, 'Guide');
  assert.deepEqual([guard.actor.p.hp, guard.actor.p.mod.Athletics, guard.actor.p.mod.Persuasion], [85, 7, 0]);
  assert.deepEqual(
    [guide.actor.p.hp, guide.actor.p.mod.Tools, guide.actor.p.mod.Stealth, guide.actor.p.mod.Persuasion],
    [64, 7, 7, 0],
  );
  for (const m of [guard, guide]) {
    assert.ok(!m.actor.slots.length && !m.actor.prepared.size && !m.sourceInventory.length);
    assert.equal(m.actor.p.level, 10);
  }
  assert.equal(peer.identity, world.partner.startsWith('Bard:') ? 'Bard' : 'Ref');
  for (const [slot, pick] of [
    [guest, world.subject],
    [peer, world.partner],
  ]) {
    assert.equal(slot.selection, game.binding.growth[pick].profileRef);
  }
  const wizard = guest.actor.p.cls === 'Wizard';
  assert.equal(prep.length, wizard ? 1 + Number(!!r.restReceipts.find((e) => e.kind === 'short-rest')) : 0);
  const rolls = [];
  for (const e of events) {
    if (e.type !== 'completion' || !['hide', 'pick-passage', 'unlock'].includes(e.adapterId)) continue;
    const roll = e.information.find((x) => x.roll).roll;
    assert.equal(e.actorId, 'rogue');
    assert.equal(e.channel, 'main');
    assert.equal(roll.modifier, 7);
    assert.equal(roll.floor, 1);
    assert.equal(roll.faces.length, 1);
    assert.equal(roll.total, roll.faces[0] + 7);
    const dc = e.adapterId === 'hide' ? 15 : 20;
    assert.equal(roll.passed, roll.total >= dc);
    rolls.push([e.at, e.adapterId, roll.faces[0], roll.passed]);
  }
  const ready = (m) =>
    [...m.actor.prepared].filter((n) => ['Arcane Eye', 'Dimension Door'].includes(n)).sort();
  const before = actions('mayor').find((e) => e.actorId === 'wizard');
  const prepared = before?.before.wizard.state.prepared;
  return {
    subject: world.subject,
    partner: world.partner,
    identity: guest.identity,
    reference: guest.selection,
    original: prepared?.filter((n) => ['Arcane Eye', 'Dimension Door'].includes(n)).sort() ?? null,
    ready: ready(guest),
    support: ready(peer),
    slots: guest.actor.p.slots,
    spare: peer.actor.p.slots,
    rolls,
  };
}
