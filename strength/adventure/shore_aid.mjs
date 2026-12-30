// A second scene on the same six-second clock. Nobody here takes another
// turn in the room. Restoring HP or custody uses the original actor and item.
import assert from 'node:assert/strict';
import { faces } from './reach_contact.mjs';
import { stream } from './contest_rounds.mjs';
import { gems } from './harbor.mjs';

const guard = 'cleric',
  caster = 'wizard';
const shore = 'cove';
const pad = {
  wizard: [380, 465, 0],
  cleric: [375, 465, 0],
  passenger: [380, 470, 0],
};
const rule = 'XPHB:stabilizing-a-character';
export function retainedConsent({ who, casterId, to, prior, dead, awake }) {
  return !dead && (awake || prior.some((v) => v.who === who && v.caster === casterId && v.to === to));
}

export function bindCare(h, { step, world, current, rally }) {
  const { member, at, channelFree, action, holder, day, clock, able, seed } = h;
  const actor = (id) => member(id).actor;
  const medicineDie = stream(seed);
  const rescue = [];
  let trip = null,
    active = null,
    last = null;
  const patient = () => actor(trip.id);
  const status = () => {
    const p = patient();
    return [p.hp, !!p.dead, !!p.stable, p.failures, p.successes];
  };
  function arrive(who, permit, ticket) {
    const p = actor(who);
    if (p.hp) return;
    assert.ok(
      !trip &&
        !p.dead &&
        permit.who === who &&
        permit.caster === caster &&
        permit.to === pad.wizard.join(','),
    );
    assert.ok(at(guard) === shore && able(guard));
    const b = current();
    const waiting = { id: guard, mod: actor(guard).p.stat[1], face: faces(seed, 'guard'), index: 5 };
    const people = b.order
      .filter((t) => ['second', 'pilot', 'guide'].includes(t.role))
      .map((t) => ({ ...t, id: { second: caster, pilot: 'warlock', guide: 'rogue' }[t.role] }))
      .filter((t) => [caster, who].includes(t.id));
    people.push({ ...waiting, total: waiting.face + waiting.mod });
    people.sort((a, b) => b.total - a.total || a.index - b.index);
    assert.equal(people.length, 3);
    trip = { id: who, permit, ticket, at: clock(), order: people, point: pad.passenger };
    trip.initial = status();
  }
  const local = (id) =>
    trip &&
    active === id &&
    able(id) &&
    at(id) === shore &&
    !rally.report().trips.some((t) => t.by === id) &&
    at(trip.id) === shore;
  const unstable = () => !patient().hp && !patient().dead && !patient().stable;
  const canHelp = (id) => local(id) && unstable() && h.rule.distance(pad[id], pad.passenger) <= 5;
  const help = action(
    'shore-aid',
    rule,
    (o) => (canHelp(o.actorId) && channelFree(o.actorId, 'main') ? [{ patient: trip.id }] : []),
    (ctx) => {
      assert.ok(canHelp(ctx.actorId));
      const check = medicineDie('shore/medicine/' + ctx.actorId + '/' + trip.id, 20);
      const mod = actor(ctx.actorId).p.mod.Medicine;
      return { ok: true, apply: true, payload: { check, mod } };
    },
    (ctx, r) => {
      const before = status(),
        { check, mod } = r.payload;
      const a = patient();
      if (check + mod >= 10) {
        a.stable = true;
        a.failures = a.successes = 0;
      }
      rescue.push({
        kind: 'medicine',
        at: clock(),
        by: ctx.actorId,
        check,
        mod,
        before,
        after: status(),
        action: ctx.actionId,
      });
    },
  );
  const contents = () => gems.filter((k) => holder(k) === trip.id);
  const mayTake = (id) =>
    local(id) &&
    channelFree(id, 'main') &&
    id === caster &&
    !patient().hp &&
    h.freeHand(id) &&
    h.rule.distance(pad[id], pad.passenger) <= 5;
  const transfer = action(
    'shore-pass',
    'project:2D-agreed-contingency',
    (o) =>
      mayTake(o.actorId)
        ? contents()
            .filter((item) => day.canLoad(o.actorId, item))
            .map((item) => ({ item, from: trip.id }))
        : [],
    (ctx) => ({
      ok: true,
      apply: true,
      effects: [
        {
          kind: 'custody',
          entityId: ctx.attempt.item,
          fromHolder: trip.id,
          toHolder: caster,
          at: shore,
        },
      ],
    }),
    (ctx) => {
      h.refresh();
      rescue.push({
        kind: 'handoff',
        at: clock(),
        by: caster,
        item: ctx.attempt.item,
        action: ctx.actionId,
      });
      rally.refresh();
    },
  );
  function tick(s) {
    if (!trip || last === clock()) return;
    const now = clock();
    last = now;
    assert.ok(now >= trip.at && (now - trip.at) % 6 === 0 && at(trip.id) === shore);
    const i = trip.order.findIndex((e) => e.id === caster);
    // The party that stayed in the room cannot interact with this sequence.
    for (const who of now === trip.at ? trip.order.slice(i + 1) : trip.order) {
      const id = who.id;
      if (id === trip.id) {
        if (unstable()) {
          const p = patient(),
            before = status();
          const n = trip.round + (now - trip.at) / 6;
          const die = medicineDie(n + '/' + id + '/' + id + '/death', 20);
          world(() => {
            p.deathSave({ die: () => die });
            rescue.push({ kind: 'death', at: now, by: id, die, before, after: status(), round: n });
          });
          if (p.hp) rally.refresh();
        }
        continue;
      }
      if (
        !able(id) ||
        at(id) !== shore ||
        rally.report().trips.some((t) => t.by === id) ||
        s.session.nextOwnTurnAt(id) > now
      )
        continue;
      if (!unstable() && !(id === caster && !patient().hp && contents().length)) continue;
      active = id;
      step(
        s,
        id,
        (v) =>
          v.attempts.find((d) => d.adapterId === 'shore-aid') ??
          v.attempts.find((d) => d.adapterId === 'shore-pass') ??
          null,
      );
      active = null;
      assert.equal(clock(), now);
    }
  }
  function finish(s) {
    if (!trip) return;
    // At most five more saves and two separately paid handoffs. No free
    // rest or wait for a random awakening. Keep uncovered actions explicit.
    for (let i = 0; i <= 8; i++) {
      tick(s);
      if (!unstable() && (patient().hp || !contents().length)) break;
      if (clock() + 6 >= h.nightAt || i === 8) break;
      s.session.advanceTo(clock() + 6);
    }
    assert.ok(!unstable());
    trip.final = status();
    trip.settled = clock();
    trip.carried = contents();
  }
  return {
    adapters: [help, transfer],
    tick,
    finish,
    arrive(id, permit, ticket) {
      arrive(id, permit, ticket);
      if (trip) trip.round = current().reveal().round;
    },
    snapshot: () => structuredClone({ trip, rescue }),
  };
}
