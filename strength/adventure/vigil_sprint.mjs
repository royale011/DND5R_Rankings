// At most one approach. A signal identifies the object, never a new
// teleport coordinate or the initiative order behind the wall.
import assert from 'node:assert/strict';
import { W, B, reference, home, gate, pile, stone, unoccupied } from './vigil_knowledge.mjs';
import { nodes, cells } from './perch_move.mjs';

export function interval(order) {
  const list = order.map((x) => x.role);
  const pilot = list.indexOf('pilot');
  const distance = (role) => (list.indexOf(role) - pilot + list.length) % list.length;
  return {
    first: distance('second') < distance('Sablewing'),
    nextRound: list.indexOf('second') < pilot,
    dragonNext: list.indexOf('Sablewing') < pilot,
  };
}

export function rush(h, current, local, engaged, events, receive) {
  const { at, clock, able, leaseFor, holder, rule } = h;
  const signal = h.operation('vigil-call', reference, {
    world(ctx) {
      assert.ok([B, W].every((id) => at(id) === home && able(id)));
      return {
        ok: true,
        apply: true,
        payload: {
          at: clock(),
          id: ctx.actionId,
          destination: gate,
          returnTo: home,
          out: W,
          willing: [W],
          carriers: [W],
          cue: ctx.attempt.cue,
        },
      };
    },
    apply(ctx, r) {
      receive(r.payload);
    },
  });
  function call(s, prior) {
    const { reach, actions } = prior.after,
      hand = reach.hand,
      eye = prior.prior.next.eye;
    const [speaker, action, spell, , start, finish, to] = actions.at(-1);
    assert.ok(
      speaker === B &&
        spell === 'cast:Dimension Door' &&
        start === finish &&
        finish === clock() &&
        to === home,
    );
    assert.ok(
      hand.actor === B &&
        !hand.control &&
        hand.ended.at === clock() &&
        hand.ended.cause === 'out-of-range' &&
        reach.discovery.actor === B &&
        reach.discovery.finding === 'loose',
    );
    const { picture, course } = eye;
    assert.ok(
      course.actor === W &&
        course.marked &&
        !course.missing &&
        picture.to === gate &&
        picture.at < clock(),
    );
    assert.deepEqual(prior.prior.next.relay.feet, [-215, -380, 0]);
    s.session.schedule({
      at: clock(),
      sourceRef: reference,
      adapterId: signal.id,
      cue: { speaker, action, hand: hand.id, picture: picture.id, object: stone },
    });
    s.session.advanceTo(clock());
  }
  let reacted = false;
  const stride = h.action(
    'vigil-stride',
    reference,
    (o) => {
      if (o.actorId !== W || local() !== W || !engaged() || !able(W)) return [];
      const b = current(),
        u = b.by(W),
        t = leaseFor(W),
        i = nodes.indexOf(at(W));
      if (
        !t ||
        i < 0 ||
        i + 1 >= nodes.length ||
        b.attached(u).length ||
        u.prone ||
        !b.eyes(u, { point: cells.at(-1) })
      )
        return [];
      // Never read the distant ledger through darkness. Closing on the
      // identified gem is a choice only during the initial dash to the pile.
      if (holder(stone) || at(stone) !== pile || !unoccupied(b, [cells[i + 1]])) return [];
      const next = rule.cost(cells[i], cells[i + 1], t.diagonal ?? 0);
      return t.moved + next.feet <= t.movement ? [{ to: nodes[i + 1], channel: 'movement' }] : [];
    },
    () => {
      const i = nodes.indexOf(at(W));
      return {
        ok: true,
        apply: true,
        effects: [h.moveEffect([W], nodes[i], nodes[i + 1])],
        payload: { i },
      };
    },
    (ctx, { payload: { i } }) => {
      const b = current(),
        u = b.by(W),
        t = leaseFor(W),
        q = cells[i + 1],
        boss = b.boss;
      assert.deepEqual(u.point, cells[i]);
      assert.ok(b.foes.slice(1).every((v) => !v.hp || b.gap(v, u.point) > 5));
      // Only one possible reaction. Resolve before moving. This healthy
      // caster cannot drop from that single hit, even on maximum dice.
      if (!reacted && boss.hp && b.eyes(boss, u) && b.gap(boss, u.point) <= 10 && b.gap(boss, q) > 10) {
        reacted = true;
        assert.ok(u.hp > 46);
        b.swing(boss, u, 'opportunity', 11, 2, 6, 6, { extra: true });
        assert.ok(u.hp);
      }
      const cost = rule.cost(u.point, q, t.diagonal ?? 0);
      t.moved += cost.feet;
      t.diagonal = cost.carry;
      u.point = [...q];
      u.sheltered = h.situation.covered;
      events.push({
        op: 'stride',
        who: W,
        id: ctx.actionId,
        at: clock(),
        i,
        point: q,
        spent: t.moved,
        cap: t.movement,
        carry: t.diagonal,
        reacted,
      });
    },
  );
  return { signal, call, stride };
}
