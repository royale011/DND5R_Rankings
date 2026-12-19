import assert from 'node:assert/strict';
import { approach } from './vigil_path.mjs';
import { PAD } from './contest_space.mjs';
import { faces } from './reach_contact.mjs';
import {
  gate,
  pile,
  stone,
  B,
  W,
  G,
  reference,
  store,
  ground,
  observation,
  intent,
  canHandle,
  rejoinOrder,
  partyGoal,
} from './vigil_knowledge.mjs';

// The caster narrates his own observations. A shuttered view does not
// update the defender's memory when the object subsequently moves.
export function response(h, access) {
  const { at, clock, holder, member, situation, rule } = h;
  const { current, world } = access;
  let seen = [],
    truth = null,
    known = null,
    plan = null,
    release = null,
    owner = null;
  let epoch = null,
    visited = -1,
    target = null;
  const turns = [],
    notices = [];
  const observer = (point) => {
    const b = current();
    const cover = (point[0] >= 160 && point[1] <= 95 && !situation.entryOpen) || situation.covered;
    return observation('glimpse', point, clock(), b, cover);
  };
  function glimpse(op, place) {
    if (!current() || epoch !== null) return;
    const witness = observer(place);
    notices.push({ ...witness, event: op });
  }
  const claim = h.operation('vigil-hold', reference, {
    world() {
      const zone = at(stone),
        b = current();
      assert.ok(
        !holder(stone) &&
          owner === null &&
          b.boss.hp > 0 &&
          b.gap(b.boss, truth) <= 5 &&
          observer(truth).visible,
      );
      return {
        ok: true,
        apply: true,
        effects: [
          { kind: 'custody', entityId: stone, at: zone, fromHolder: null, toHolder: store(zone) },
        ],
        payload: { zone },
      };
    },
    apply(ctx, { payload }) {
      owner = { at: clock(), key: ctx.actionId, zone: payload.zone };
      current().boss.guarding = true;
    },
  });
  function start(first) {
    const b = current();
    assert.ok(b && !b.present().length && !holder(stone));
    const alert = first.reach.alert;
    const cue = alert.trigger;
    if (cue === 'landing')
      seen.push({ at: alert.at, kind: 'visitor', event: 'arrival', point: PAD.pilot });
    if (cue === 'guide') {
      const contacts = access.contacts();
      const contact = contacts.find(
        (o) => o.at === alert.at && o.actorId === G && o.seen && o.zone.startsWith('B13-'),
      );
      const own = contact?.contacts.find((g) => g.id === 'Sablewing');
      if (own?.found && own.channels.some((x) => x !== 'hearing'))
        seen.push({
          at: alert.at,
          kind: 'visitor',
          event: 'guide',
          point: contact.point ?? ground(contact.zone),
        });
    }
    const hand = first.reach.hand;
    if (hand) {
      const own = hand.signals[0];
      if (own.sight || own.blind)
        seen.push({ at: hand.at, kind: 'gem', event: 'grip', point: ground(pile) });
      else if (own.heard) seen.push({ at: hand.at, kind: 'visitor', event: 'voice', point: PAD.pilot });
    }
    for (const e of notices)
      if (e.visible) seen.push({ at: e.at, kind: 'gem', event: e.event, point: e.point });
    // Last visible movement before the return spell. There is no
    // automatic information about the far side of a teleport.
    for (const id of [B, G]) {
      const t = b.by(id);
      if (b.eyes(b.boss, { ...t, escaped: false }))
        seen.push({ at: clock(), kind: 'visitor', event: 'last-seen', point: [...t.point] });
    }
    truth = [...ground(at(stone))];
    known = { identification: first.reach.discovery?.finding === 'loose', drew: !!hand?.control };
    plan = intent(situation.vigil, seen, truth);
    target = partyGoal(known);
    epoch = { when: clock(), round: b.round };
    const order = rejoinOrder(b.order, faces(h.seed, 'second'), member(W).actor.p.stat[1]);
    const rank = (k) => order.findIndex((q) => q.role === k);
    release = { order, start: rank('pilot'), dragon: rank('Sablewing') };
  }
  function advance(until) {
    const b = current(),
      i = (clock() - epoch.when) / 6;
    assert.ok(i >= 0 && Number.isInteger(i));
    if (visited === i) return;
    assert.equal(i, visited + 1);
    visited = i;
    if (i === 0 && release.dragon < release.start) return;
    if (until === 'before-pilot' && release.dragon > release.start) {
      visited--;
      return;
    }
    const round = i + epoch.round;
    const row = {
      round,
      at: clock(),
      begin: [...b.boss.point],
      before: { breath: b.boss.breath, legend: b.boss.legend },
    };
    world(() => {
      row.recharge = b.idle(round);
      if (i === 0 || !turns.length) {
        if (plan.goal) row.flight = approach(b.geometry, rule, b.boss, b.foes, plan.goal);
      }
    });
    const distance = b.gap(b.boss, truth),
      available = observer(truth);
    const atGoal = plan.goal && b.gap(b.boss, plan.goal) <= 5;
    row.end = [...b.boss.point];
    row.distance = distance;
    row.saw = available.visible;
    row.breath = b.boss.breath;
    if (!owner && atGoal && canHandle(plan, distance, available.visible, !holder(stone))) {
      const s = h.get();
      s.schedule({ at: clock(), sourceRef: reference, adapterId: claim.id });
      s.advanceTo(clock());
      row.held = owner.key;
    }
    turns.push(row);
  }
  return {
    claim,
    start,
    glimpse,
    advance,
    location: () => target,
    release: () => release,
    truth: () => truth,
    report: () =>
      structuredClone({ epoch, notices, seen, known, target, plan, truth, turns, owner, release }),
  };
}
