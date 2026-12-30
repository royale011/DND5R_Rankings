// Unconscious is not merely a reduction in hit points. Inventory distinguishes
// items in a hand from loads already secured with another interaction.
import assert from 'node:assert/strict';
const gem = 'B13-gem',
  ref = 'XPHB:unconscious-and-prone';
export function changes(h, encounter, acting) {
  const { get, operation, action, member, held, holder, at, clock, leaseFor, refresh } = h;
  const events = [];
  const drop = operation('perch-fall', ref, {
    world(ctx) {
      const id = ctx.attempt.who,
        u = encounter().by(id);
      assert.ok(u && u.pc && !u.hp && u.prone && !u.escaped);
      const from = at(id),
        items = [...held.get(id)];
      assert.ok(items.every((k) => holder(k) === id));
      return {
        ok: true,
        apply: true,
        effects: items.map((entityId) => ({
          kind: 'custody',
          entityId,
          at: from,
          fromHolder: id,
          toHolder: null,
        })),
        payload: { id, items, from },
      };
    },
    apply(ctx, { payload: { id, items, from } }) {
      held.set(id, []);
      refresh();
      const b = encounter();
      events.push([clock(), b.round, id, from, items, holder(gem), ctx.actionId]);
      b.record('dropped', id, from, items, ctx.actionId);
    },
  });
  function flush() {
    const b = encounter();
    for (const u of b.heroes) {
      if (!u.fell) continue;
      u.fell = false;
      if (u.escaped) continue;
      const s = get();
      s.schedule({ at: clock(), adapterId: drop.id, sourceRef: ref, who: u.id });
      s.advanceTo(clock());
    }
  }
  const stand = action(
    'perch-rise',
    ref,
    (o) => {
      const id = o.actorId,
        t = leaseFor(id);
      if (id !== acting() || !t || !encounter()?.by(id)?.prone) return [];
      const feet = Math.floor(member(id).actor.p.speed / 2);
      return feet > 0 && t.moved + feet <= t.movement ? [{ channel: 'movement', feet }] : [];
    },
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const id = ctx.actorId,
        t = leaseFor(id),
        b = encounter(),
        u = b.by(id);
      assert.ok(u.prone && u.hp > 0 && ctx.attempt.feet === Math.floor(member(id).actor.p.speed / 2));
      u.prone = false;
      t.moved += ctx.attempt.feet;
      b.record('rise', id, t.moved, ctx.actionId);
    },
  );
  function loose(id) {
    const b = encounter();
    if (
      !b ||
      !b.by(id)?.hp ||
      !events.some((e) => e[4].includes(gem)) ||
      at(id) !== at(gem) ||
      holder(gem) !== null
    )
      return false;
    const u = b.by(id);
    return b.eyes(u, { point: u.point, sheltered: u.sheltered });
  }
  return { adapters: [stand, drop], flush, loose, events };
}
