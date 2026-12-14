// Read committed actions and the physical ledger after play. The controller
// cannot use this information to choose a spell or decide whether to risk it.
import assert from 'node:assert/strict';
import { gem, scout, transport, spot, loot } from './reach_contact.mjs';

export function witness({ game, r, actions, events, hash }) {
  const state = r.coveDay.reach;
  const casts = actions('cast:Mage Hand'),
    pulls = actions('draw-sapphire');
  const reports = actions('inspect-hoard'),
    jumps = actions(transport);
  const { hand, discovery, alert } = state;
  const pilot = jumps[0]?.actorId ?? null;
  const people = game.party.actors;
  const person = (id) => people.find((p) => p.id === id);
  const builds = people.map((p) => {
    const choices = p.access?.()?.classCantrips ?? [];
    const acquired = p.access?.()?.grants?.filter((g) => g.acquisition === 'acquired') ?? [];
    for (const name of choices) {
      assert.ok(p.actor.p.known.has(name) && acquired.some((g) => g.resource === name));
    }
    return [p.id, p.actor.p.stat[1], [...choices].sort(), p.selection];
  });
  assert.equal(casts.length, Number(!!hand));
  assert.equal(pulls.length, Number(!!hand?.control));
  assert.equal(reports.length, Number(!!discovery));
  assert.equal(state.closed, jumps.length === 2);
  const promise = actions('offer-passage').find((t) => jumps.length && t.at > jumps[0].at);
  if (jumps.length) {
    assert.ok(
      promise &&
        promise.actorId === scout &&
        promise.declaration.to === pilot &&
        promise.at - promise.startedAt === 6,
    );
    assert.deepEqual(jumps[0].information.find((r) => r.outcome).ids, [pilot, scout]);
  }
  if (discovery) {
    const [e] = reports;
    assert.equal(e.actorId, pilot);
    assert.equal(e.channel, 'main');
    assert.ok(e.at >= promise.at && e.at === discovery.at && e.actionId === discovery.id);
    assert.ok(
      r.coveDay.briefings.some(
        (t) => t.id === pilot && t.at < e.at && t.facts.includes('blue sapphire eyes'),
      ),
    );
    assert.ok(
      actions('take').some((a) => a.declaration.item === 'B6-gem' && a.actorId === scout && a.at < e.at),
    );
  }
  if (hand) {
    const [c] = casts,
      cost = c.payment.cost;
    assert.ok(c.at >= discovery.at + 6 && c.at === hand.at && c.actionId === hand.id && c.actorId === pilot);
    const [g] = person(pilot).sourceInventory.filter((g) => g.grantId === c.payment.claim.grantId);
    assert.equal(g.basis, 'class-cantrip');
    assert.ok(
      person(pilot)
        .access()
        .grants.some((x) => x.id === g.grantId && x.acquisition === 'acquired'),
    );
    assert.ok(g.resource === 'Mage Hand' && g.printRef.pointer === '/spell/217');
    assert.ok(c.channel === 'main' && cost.rank === 0 && cost.slotRank === null && cost.duration === 6);
    assert.deepEqual(c.before[pilot].state.slots, c.after[pilot].state.slots);
    assert.equal(c.before[pilot].state.con, c.after[pilot].state.con);
    assert.deepEqual(
      c.changes.map((t) => [t.id, t.oldHolder, t.holder, t.from, t.at]),
      [[gem, null, 'sapphire-hand', loot, loot]],
    );
    assert.ok(hand.ended && hand.ended.at <= hand.at + 60);
    if (hand.control) {
      const [p] = pulls;
      assert.ok(
        p.actionId === hand.control.id &&
          p.channel === 'main' &&
          p.at === hand.control.at &&
          p.actorId === pilot,
      );
      assert.ok(p.at >= c.at + 6 && p.at < hand.until && !alert);
      assert.deepEqual(
        p.changes.find((t) => t.id === gem),
        { id: gem, from: loot, at: spot, oldHolder: 'sapphire-hand', holder: null },
      );
      assert.ok(
        actions('take').some(
          (t) =>
            t.at >= p.at &&
            t.actorId === scout &&
            t.declaration.item === gem &&
            t.changes.some((x) => x.id === gem && x.from === spot && x.holder === scout),
        ),
      );
    }
    if (hand.ended.cause === 'out-of-range') assert.equal(hand.ended.at, jumps[1].at);
    else
      assert.ok(
        hand.ended.at === hand.until &&
          events.some(
            (t) => t.type === 'world' && t.adapterId === 'end-sapphire-hand' && t.at === hand.until,
          ),
      );
  }
  if (alert) {
    const last = events.filter(
      (t) =>
        t.type === 'completion' &&
        t.at >= alert.at &&
        t.at <= (alert.departed ?? r.nightAt) &&
        [pilot, scout].includes(t.actorId),
    );
    if (alert.departed) {
      assert.ok(
        jumps[1].at === alert.departed &&
          alert.departed - alert.at <= 6 &&
          alert.distance <= 5 &&
          alert.consent,
      );
      assert.ok(jumps[1].changes.some((c) => c.id === scout && c.at === 'cove'));
      assert.ok(alert.decision === 'warning' || alert.rolls[0].role === 'pilot');
    } else assert.equal(jumps.length, 1);
    const start = last.findIndex(
      (t) => t.adapterId === (alert.trigger === 'spell' ? 'cast:Mage Hand' : 'move'),
    );
    assert.ok(start >= 0);
    assert.deepEqual(
      last.slice(start + 1).map((t) => t.adapterId),
      alert.departed ? [transport] : [],
    );
  }
  const beginning = events.filter((e) => e.type === 'start');
  const prefix = (e) =>
    e
      ? hash(
          beginning
            .slice(0, 1 + beginning.findIndex((t) => t.actionId === e.actionId))
            .map((t) => [t.at, t.actorId, t.declaration]),
        )
      : null;
  const walking = actions('move')
    .filter((e) => e.actorId === scout && e.declaration.to.startsWith('B13-'))
    .map((e) => {
      const change = e.changes.find((c) => c.id === scout);
      return [e.at, change.from, e.declaration.to, change.at];
    });
  const budgets = game
    .turns()
    .filter((t) => t.id === scout && walking.some((m) => m[0] === t.at))
    .map((t) => [t.at, t.movementBudget, t.moved]);
  return {
    ...state,
    walking,
    budgets,
    builds,
    pilot,
    consent: promise?.at ?? null,
    before: prefix(reports[0]),
    throughCast: prefix(casts[0]),
  };
}
