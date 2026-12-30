// Observe the completed day. A genuine victory is a fact even if retrieval
// still needs assistance. No creature statistic is an input from the caller.
import { openStormCove, playCove } from './storm_cove.mjs';
import { createHash } from 'node:crypto';
import { delivery } from './harbor_check.mjs';
import { rule } from './grid_rule.mjs';
import { checkCrew } from './harbor_roles.mjs';
import assert from 'node:assert/strict';
const hash = (x) => createHash('sha256').update(JSON.stringify(x)).digest('hex');
export function run({ label, world, policy }) {
  const game = openStormCove(world);
  const r = playCove(game, policy);
  const events = game.session.audit(),
    end = events.filter((t) => t.type === 'completion');
  const starts = events.filter((e) => e.type === 'start');
  const actions = (name) => end.filter((e) => e.adapterId === name);
  const battle = game.league.report();
  assert.deepEqual(game.session.assessment().executionFaults, []);
  assert.equal(r.coverage.rankEligible, false);
  const installed = ['B6-gem', 'B13-gem'].map(
    (id) => actions('install').find((t) => t.declaration.item === id)?.at ?? null,
  );
  const port = delivery({ r, events, party: game.party.actors.map((m) => m.id), installed, policy, hash });
  const prefix = (e) =>
    e
      ? hash(
          starts
            .slice(0, 1 + starts.findIndex((k) => k.actionId === e.actionId))
            .map((t) => [t.at, t.actorId, t.declaration]),
        )
      : null;
  const paid = [];
  const turns = new Map();
  for (const e of end.filter((v) => v.payment?.paid)) {
    const [p, ...extra] = events.filter(
      (t) => t.type === 'payment' && t.actionId === e.actionId && t.accepted,
    );
    assert.ok(p && !extra.length);
    const id = e.actorId;
    const m = game.party.actors.find((v) => v.id === id);
    const { spell, rank, grantId, route } = e.payment.claim;
    const source = m.sourceInventory.find((g) => g.grantId === grantId);
    assert.ok(source && source.resource === spell && source.families.includes(route));
    if (rank) {
      assert.ok(e.before[id].state.prepared.includes(spell));
      assert.equal(p.before[id].state.slots[rank - 1] - p.after[id].state.slots[rank - 1], 1);
      const key = id + '/' + e.at;
      assert.ok(!turns.has(key));
      turns.set(key, true);
    } else {
      assert.ok(route === 'cantrip' && m.access().classCantrips.includes(spell));
      assert.deepEqual(p.before[id].state.slots, p.after[id].state.slots);
    }
    paid.push([e.at, id, spell, rank, e.channel, e.actionId]);
  }
  assert.deepEqual(
    paid.filter((x) => !['Mage Hand', 'Arcane Eye', 'Dimension Door'].includes(x[2])),
    battle.charges,
  );
  const travel = actions('cast:Dimension Door').map((e) => {
    const q = e.information.find((t) => t.outcome);
    assert.equal(q.outcome, 'arrival');
    const friend = e.declaration.companion;
    if (friend) {
      const offer = actions('offer-passage').findLast(
        (t) => t.actorId === friend && t.declaration.to === e.actorId && t.at <= e.at,
      );
      assert.ok(
        offer &&
          offer.at - offer.startedAt === 6 &&
          (!e.declaration.to.startsWith('cove') || offer.at > actions('cast:Dimension Door')[0].at),
      );
    }
    assert.deepEqual(q.ids, [e.actorId, ...(friend ? [friend] : [])]);
    for (const id of q.ids) assert.ok(e.changes.some((t) => t.id === id && t.at === q.to));
    assert.ok(q.feet === rule.span(q.offset) && q.feet <= 500);
    return [e.at, e.actorId, friend, q.to, e.payment.cost.rank, q.feet, q.offset];
  });
  const slots = game.party.actors.map((m) => {
    const initial = m.actor.p.slots;
    const balance = initial.map(
      (n, i) =>
        n -
        paid.filter((x) => x[1] === m.id && x[3] === i + 1).length -
        battle.shields.filter((x) => x[1] === m.id && x[2] === i + 1).length,
    );
    assert.deepEqual(balance, m.actor.slots);
    return [m.id, m.identity, m.actor.hp, m.actor.dead, initial, balance, game.session.position(m.id).at];
  });
  const victims = r.victims.map((t) => {
    const exit = end.find(
      (e) =>
        e.at >= r.fireAt &&
        e.changes.some((x) => x.id === t.id && x.from !== 'fire-safe' && x.at === 'fire-safe'),
    );
    assert.ok(exit && t.hp > 0 && t.at === 'fire-safe' && !t.dead && exit.at < r.relief.at);
    return [t.id, exit.at];
  });
  const crew = checkCrew({ game, world, policy, r, events, actions, prep: r.coveDay.scout.periods });
  const contact = game.contacts().find((t) => t.actorId === 'rogue' && t.seen);
  const observer = contact?.contacts.find((t) => t.found);
  const roster = slots.map((t) => t[1]);
  const journal = r.coveDay.eye;
  const research = {
    source: journal.picture?.at ?? null,
    relay: r.coveDay.relay?.received ?? null,
    note: r.coveDay.relay?.feet ?? null,
    legs: journal.log.length,
    shapeAt: battle.shape?.at ?? null,
  };
  const prefixEvent = actions('cast:Mage Hand')[0] ?? actions('inspect-hoard')[0];
  return {
    label,
    mode: rule.mode,
    seed: world.seed,
    battle,
    port,
    paid,
    travel,
    slots,
    victims,
    vane: r.cardAssessment.parts[1].value,
    fire: r.cardAssessment.parts[0].value,
    gap: r.coverage.gaps.map((g) => g.reason),
    reach: r.coveDay.reach,
    roster,
    ready: crew.ready,
    peer: crew.support,
    knowledge: research,
    checks: crew.rolls,
    reference: crew.reference,
    approach: prefix(actions('cast:Dimension Door')[0]),
    opening: prefix(prefixEvent),
    touch: observer ? [contact.zone, observer.id, observer.distanceFt ?? null, contact.point ?? null] : null,
    worldAt: r.at,
    rankEligible: false,
  };
}
for (const req of JSON.parse(process.argv[2])) console.log(JSON.stringify(run(req)));
