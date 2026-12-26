import assert from 'node:assert/strict';
import { nodes, cells } from './perch_move.mjs';
import { stone, pile, gate } from './vigil_knowledge.mjs';
import { close } from './contest_space.mjs';
const ref = 'project:B13-on-foot-to-landing';

// An independent capability probe, ending immediately after this turn.
// Reaching this local landing does not prove exit from the lair or the cove.
export function retreat(h, access, mate, events, acting) {
  const b = access.current;
  const { at, clock, holder, channelFree, leaseFor, action } = h;
  let marker = null;
  function start() {
    const u = b().by(mate);
    return (
      h.situation.grasp.alternative === 'foot' &&
      !marker &&
      at(mate) === pile &&
      holder(stone) === mate &&
      events.some((q) => q.op === 'check' && q.passed && q.reaction) &&
      u.hp &&
      !u.prone &&
      !u.escaped &&
      !b().attached(u).length &&
      channelFree(mate, 'main')
    );
  }
  const disengage = action(
    'grasp-disengage',
    ref,
    (o) => (o.actorId === mate && acting() === mate && start() ? [{}] : []),
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const t = leaseFor(mate),
        hero = b().by(mate);
      assert.ok(close(hero.point, [155, 110, 0]) && t.moved === 0);
      marker = {
        op: 'disengage',
        who: mate,
        id: ctx.actionId,
        at: clock(),
        budget: t.movement,
        token: t.token,
      };
      events.push(marker);
    },
  );
  const step = action(
    'grasp-walk',
    ref,
    (o) => {
      if (
        o.actorId !== mate ||
        !marker ||
        acting() !== mate ||
        leaseFor(mate)?.token !== marker.token ||
        at(mate) === gate ||
        holder(stone) !== mate
      )
        return [];
      const i = nodes.indexOf(at(mate)),
        room = b(),
        u = room.by(mate),
        next = cells[i - 1],
        t = leaseFor(mate);
      if (
        i <= 0 ||
        !u.hp ||
        room.attached(u).length ||
        !room.geometry.valid(
          u,
          next,
          room.units.filter((v) => !v.escaped),
        ) ||
        !room.eyes(u, { point: next }) ||
        t.moved + 5 > t.movement
      )
        return [];
      return [{ channel: 'movement', to: nodes[i - 1] }];
    },
    (ctx) => {
      const from = at(mate),
        to = ctx.attempt.to;
      return { ok: true, apply: true, effects: [h.moveEffect([mate], from, to)], payload: { from, to } };
    },
    (ctx, r) => {
      const { from, to } = r.payload,
        t = leaseFor(mate),
        u = b().by(mate);
      const end = cells[nodes.indexOf(to)],
        cost = h.rule.cost(u.point, end, t.diagonal ?? 0);
      assert.ok(t.token === marker.token && cost.feet === 5 && cost.carry === 0);
      events.push({
        op: 'walk',
        id: ctx.actionId,
        at: clock(),
        who: mate,
        from,
        to,
        origin: u.point,
        end,
        paid: t.moved + 5,
      });
      t.moved += 5;
      u.point = [...end];
      u.sheltered = h.situation.covered || (to === gate && !h.situation.entryOpen);
      b().record('grasp-foot', mate, ctx.actionId, to, end);
    },
  );
  return {
    adapters: [disengage, step],
    choose: (view) => view.attempts.find((v) => v.adapterId === (marker ? step : disengage).id),
    active: () => marker !== null,
  };
}
