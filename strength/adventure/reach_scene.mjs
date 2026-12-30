// Single attempt at a visible, loose gem. The caster, the scout, and the
// thing in the hand have different positions and authority throughout.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { line } from './grid_geometry.mjs';
import { response, order, sense, spot, loot, gem, scout } from './reach_contact.mjs';
const source = '5etools-src/data/spells/spells-xphb.json#/spell/217';
const magic = 'Mage Hand',
  grip = 'sapphire-hand',
  ruleSource = 'project:2D-assess-loot';
const grab = 'cast:' + magic;
// Non-actor carrier in the custody ledger. Has no IO or permitted travel except lane.
export const piece = { id: grip, kind: 'passenger', zone: loot };
export const lane = { id: loot + '>' + spot, from: loot, to: spot, sourceRef: source };
const asEffect = (fromHolder, toHolder, at) => ({ kind: 'custody', entityId: gem, at, fromHolder, toHolder });

export function bindReach(h, { situation, rule, lookouts, coords, seed, b13Cover, briefings, agreements }) {
  const { at, holder, able, clock, member, leaseFor, hidden, channelFree } = h;
  const { object, noise, reply } = situation;
  assert.ok(['loose', 'buried', 'blocked', 'heavy', 'unknown'].includes(object));
  assert.ok(['contest', 'hail', 'unknown'].includes(reply));
  assert.ok(Number.isInteger(noise) && noise >= 2 && noise <= 12);
  const mass = (item) => (item === gem && object === 'heavy' ? 11 : 1);
  const feet = rule.distance(coords[spot], coords[loot]);
  let discovery = null,
    hand = null,
    alert = null,
    released = false,
    scheduled = false,
    closed = false;
  const choice = () => agreements.get(scout);
  const standing = (id) =>
    choice()?.zone === spot && choice().to === id && able(scout) && able(id) && at(id) === spot;
  const near = (id) => rule.distance(coords[at(id)], coords[spot]) <= 5;
  const tell = (id) => (discovery?.actor === id ? discovery : null);
  const there = (id) => at(id) === spot && at(scout) === spot && standing(id) && !alert;
  const free = (id) => !closed && there(id) && channelFree(id, 'main');
  const identified = (id) =>
    briefings.get(id)?.facts.includes('blue sapphire eyes') && holder('B6-gem') === scout;
  // A supported source entry may still be merely eligible.
  const learned = (id) => {
    const m = member(id);
    return at(id) === spot && !!m?.actor.p.known.has(magic) && !!m.access()?.classCantrips?.includes(magic);
  };
  const pointable = (id) =>
    tell(id)?.finding === 'loose' &&
    mass(gem) <= 10 &&
    feet <= 30 &&
    there(id) &&
    holder(gem) === null &&
    at(gem) === loot;
  const assess = h.action(
    'inspect-hoard',
    ruleSource,
    (o) => (free(o.actorId) && !discovery ? [{}] : []),
    (ctx) => {
      const name = identified(ctx.actorId) ? object : 'unknown';
      return {
        ok: true,
        apply: true,
        payload: {
          actor: ctx.actorId,
          at: clock(),
          id: ctx.actionId,
          finding: name,
          feet: ['blocked', 'unknown', 'buried'].includes(name) ? null : feet,
        },
      };
    },
    (_, r) => {
      discovery = r.payload;
    },
  );
  function proposals(o) {
    const id = o.actorId;
    if (!pointable(id) || !learned(id) || !free(id) || hand || clock() + 60 >= h.nightAt) return [];
    const m = member(id);
    return m.sourceInventory
      .filter(
        (x) =>
          x.resource === magic &&
          x.basis === 'class-cantrip' &&
          x.families.includes('cantrip') &&
          x.printRef?.sourceId === 'XPHB:' + source &&
          x.printRef.sha256 === '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
      )
      .flatMap((g) =>
        m.io.enumerate(
          { actorId: id, claim: { spell: magic, grantId: g.grantId, rank: 0, route: 'cantrip' } },
          m.io.snapshot(),
        ),
      )
      .filter((q) => q.cost.duration === 6 && q.cost.channel === 'main')
      .map((q) => ({ grantId: q.cost.grantId, target: gem }));
  }
  const modifiers = (id) => member(id).actor.p.stat[1];
  function react(id, signals, contact, location) {
    assert.ok(!alert);
    if (!contact && !signals.some((v) => v.heard || v.blind || v.sight)) return;
    const distance = rule.distance(coords[at(id)], location);
    const spoken = signals.some((v) => v.heard);
    const visual = contact || signals.some((v) => v.sight || v.blind);
    const rolling = reply !== 'unknown' && (visual || reply !== 'hail');
    const rolls = rolling ? order(seed, id, { [id]: modifiers(id), [scout]: modifiers(scout) }) : [];
    const consent = standing(id);
    const decision = response({
      signals,
      contact,
      reply,
      first: rolls[0]?.role,
      consent,
      near: distance <= 5,
    });
    alert = {
      actor: id,
      at: clock(),
      decision,
      rolls,
      visual,
      spoken,
      distance,
      consent,
      trigger: contact ? 'guide' : 'spell',
      signals,
    };
    if (!['warning', 'first-withdrawal'].includes(decision)) {
      h.unbound();
      h.missing('Sablewing contact before shared escape: ' + decision);
    }
  }
  // A warning or first initiative slot is one opportunity for a retreat.
  // It never buys a second Magic action followed by another free turn.
  const cast = h.operation(grab, source, {
    propose: proposals,
    precheck(o, d) {
      assert.ok(proposals(o).some((x) => same(x, h.clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: { timing: 'start', claim: { spell: magic, grantId: d.grantId, rank: 0, route: 'cantrip' } },
      };
    },
    resolve(ctx) {
      const id = ctx.actorId;
      assert.ok(ctx.paid && pointable(id) && at(grip) === loot && object === 'loose');
      const signals = sense(rule, lookouts, coords[spot], coords[loot], b13Cover, noise);
      return { ok: true, apply: true, effects: [asEffect(null, grip, loot)], payload: { signals } };
    },
    apply(ctx, { payload }) {
      const id = ctx.actorId;
      hidden.delete(id);
      hand = { actor: id, at: clock(), until: clock() + 60, id: ctx.actionId, signals: payload.signals };
      react(id, hand.signals, false, coords[spot]);
    },
  });
  function canDraw(id) {
    return (
      hand &&
      hand.actor === id &&
      there(id) &&
      holder(gem) === grip &&
      at(grip) === loot &&
      clock() >= hand.at + 6 &&
      clock() < hand.until &&
      rule.distance(coords[at(id)], coords[loot]) <= 30
    );
  }
  const draw = h.action(
    'draw-sapphire',
    source,
    (o) => (free(o.actorId) && canDraw(o.actorId) ? [{}] : []),
    (ctx) => {
      assert.ok(canDraw(ctx.actorId));
      const cells = line(coords[loot], coords[spot]),
        cost = rule.walk(cells);
      assert.ok(cost.feet <= 30 && cells.every((p) => rule.distance(coords[spot], p) <= 30));
      return {
        ok: true,
        apply: true,
        effects: [
          {
            kind: 'transfer',
            mode: 'movement',
            edgeId: lane.id,
            from: loot,
            to: spot,
            ids: [grip],
            capacity: 2,
            loads: [grip, gem].map((id) => ({ id, units: 1 })),
          },
          asEffect(grip, null, spot),
        ],
        payload: { feet: cost.feet },
      };
    },
    (ctx, r) => {
      hand.control = { at: clock(), id: ctx.actionId, feet: r.payload.feet };
      released = true;
    },
  );
  const fade = h.operation('end-sapphire-hand', source, {
    world(ctx) {
      assert.ok(hand && ctx.attempt.cast === hand.id && clock() === hand.until);
      if (hand.ended) return { ok: true, apply: false };
      return { ok: true, apply: true, effects: holder(gem) === grip ? [asEffect(grip, null, at(grip))] : [] };
    },
    apply() {
      hand.ended = { at: clock(), cause: 'timeout' };
    },
  });
  return {
    mass,
    adapters: [assess, cast, draw, fade],
    after(session) {
      if (!hand || scheduled || hand.ended) return;
      session.schedule({ at: hand.until, cast: hand.id, sourceRef: source, adapterId: fade.id });
      scheduled = true;
    },
    arrived(id, zone) {
      if (id === scout && zone === loot && ['buried', 'unknown'].includes(object) && !alert) {
        h.unbound();
        h.missing('No identified loose sapphire after approach, close search not resolved');
      }
    },
    encounter(id, zone, d) {
      const pilot = choice()?.to;
      if (!pilot || id !== scout || !zone.startsWith('B13-') || !d.seen || closed) return false;
      if (!alert) react(pilot, [], true, d.point ?? coords[zone]);
      return true;
    },
    canTake() {
      return !alert && object !== 'buried' && object !== 'unknown';
    },
    canCollect(id) {
      return released && at(id) === spot && at(gem) === spot && !alert;
    },
    beside(id, p) {
      return p === scout && standing(id) && near(p) && alert?.actor === id;
    },
    preserve(id) {
      return id === scout && choice()?.zone === spot && at(id) !== 'cove';
    },
    lock() {
      return !!alert && !closed;
    },
    escape(id) {
      return (
        !alert ||
        (!closed &&
          alert.actor === id &&
          ['warning', 'first-withdrawal'].includes(alert.decision) &&
          clock() <= alert.at + 6 &&
          standing(id) &&
          near(scout))
      );
    },
    leaveEffects(id) {
      if (hand && hand.actor === id && !hand.ended && holder(gem) === grip)
        return [asEffect(grip, null, at(grip))];
      return [];
    },
    returned(id) {
      if (hand && hand.actor === id && !hand.ended) hand.ended = { at: clock(), cause: 'out-of-range' };
      if (alert) {
        assert.ok(id === alert.actor);
        alert.departed = clock();
      }
      closed = true;
    },
    view(id) {
      return {
        learned: learned(id),
        inspection: tell(id),
        alert: !closed && alert?.actor === id,
        ready: !closed && !hand?.ended && hand?.actor === id && holder(gem) === grip && clock() < hand.until,
      };
    },
    report() {
      return structuredClone({ discovery, hand, alert, closed, lb: mass(gem) });
    },
  };
}
