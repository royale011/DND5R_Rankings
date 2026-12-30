// A single announced relay. The Bard remembers the visible site. Both
// casters have been to the shore and can pay for a return on their own turn.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import {
  W,
  B,
  H,
  G,
  home,
  gate,
  pile,
  team,
  places,
  stone,
  reference,
  unoccupied,
  ground,
} from './vigil_knowledge.mjs';
import { response } from './vigil_response.mjs';
import { stream } from './contest_rounds.mjs';
import { payments } from './contest_actions.mjs';
import { faces } from './reach_contact.mjs';
const first = 'B6-gem',
  party = [B, W],
  spell = 'Dimension Door';
const source = '5etools-src/data/spells/spells-xphb.json#/spell/99';
const find = (v, k, ok = () => true) => v.attempts.find((q) => q.adapterId === k && ok(q));

export function continuation(h, access) {
  const {
    at,
    get,
    clock,
    operation,
    action,
    rule,
    member,
    holder,
    channelFree,
    able,
    leaseFor,
    moveEffect,
    nightAt,
    load,
    strength,
  } = h;
  const { current, world, acting, instruct, flush } = access,
    b = current;
  const defender = response(h, access),
    actor = (id) => member(id).actor;
  const events = [],
    random = stream(h.seed);
  let ready = null,
    departed = null,
    back = null,
    collision = null,
    local = null;
  const available = (id) => able(id) && load(id) <= strength(id) * 15;
  function quotes(id) {
    const m = member(id);
    if (!m.actor.prepared.has(spell)) return [];
    const options = [];
    for (const g of m.sourceInventory) {
      if (
        g.resource !== spell ||
        !g.families?.includes('slot') ||
        g.printRef?.path + '#' + g.printRef?.pointer !== source
      )
        continue;
      const claim = { spell, grantId: g.grantId, route: 'slot' };
      for (const { cost: c } of m.io.enumerate({ actorId: id, claim }, m.io.snapshot())) {
        if (c.channel === 'main' && c.duration === 6) options.push({ ...claim, rank: c.rank });
      }
    }
    return options.sort((x, y) => x.rank - y.rank);
  }
  const enough = (id) =>
    actor(id).prepared.has(spell) &&
    member(id).sourceInventory.some(
      (t) =>
        t.resource === spell &&
        t.families?.includes('slot') &&
        t.printRef?.path + '#' + t.printRef?.pointer === source,
    ) &&
    actor(id)
      .slots.slice(3)
      .reduce((a, x) => a + x, 0) >= (id === B ? 2 : 1);
  const eligible = () =>
    defender.location() && !ready && party.every((id) => at(id) === home && available(id) && enough(id));
  const consent = operation('vigil-agree', reference, {
    propose: (o) => (o.actorId === W && eligible() ? [{ with: B, to: defender.location() }] : []),
    precheck(o, d) {
      assert.ok(this.propose(o).some((q) => same(q, h.clean(d))));
      return { channel: 'exclusive', duration: 6, payment: null };
    },
    resolve(ctx) {
      assert.ok(eligible() && ctx.actorId === W);
      return {
        ok: true,
        apply: true,
        payload: {
          at: clock(),
          id: ctx.actionId,
          destination: defender.location(),
          returnTo: home,
          out: B,
          willing: [...party],
          carriers: [...party],
        },
      };
    },
    apply(ctx, r) {
      ready = r.payload;
    },
  });
  function offers(o) {
    const id = o.actorId;
    if (
      !ready ||
      back ||
      collision ||
      local !== id ||
      !party.includes(id) ||
      !available(id) ||
      !channelFree(id, 'main')
    )
      return [];
    const inward = departed === null,
      from = inward ? home : ready.destination;
    if ((inward && id !== B) || at(id) !== from) return [];
    const u = b().by(id),
      friend = id === B ? W : B,
      v = b().by(friend);
    if (!inward && (!b().breathing(u) || b().attached(u).length)) return [];
    const solo = !inward && v.actor.dead;
    if (
      !solo &&
      (at(friend) !== from ||
        !ready.willing.includes(friend) ||
        load(friend) > strength(friend) * 15 ||
        (inward
          ? !able(friend)
          : v.escaped || b().attached(v).length || b().distance(u, v) > 5 || (!v.hp && !b().eyes(u, v))))
    )
      return [];
    const claim = quotes(id)[0];
    if (!claim) return [];
    return [{ to: inward ? ready.destination : home, friend: solo ? null : friend, claim }];
  }
  const jump = operation('vigil-door', source, {
    propose: offers,
    precheck(o, d) {
      assert.ok(offers(o).some((q) => same(q, h.clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      const id = ctx.actorId,
        { to, friend, claim } = ctx.attempt;
      const list = friend ? [id, friend] : [id],
        from = at(id),
        inside = to !== home;
      const points = inside ? places[to] : list.map((who) => places[home][party.indexOf(who)]);
      const start = inside ? places[home][0] : b().by(id).point;
      const offset = points[0].map((x, i) => x - start[i]),
        feet = rule.span(offset);
      assert.ok(ctx.paid && feet <= 500 && (!friend || rule.distance(points[0], points[1]) === 5));
      const obstruction = inside && !unoccupied(b(), points);
      const dice = obstruction ? Array.from({ length: 4 }, () => random('door/collision', 6)) : [];
      return {
        ok: true,
        apply: true,
        effects: obstruction
          ? []
          : list.map((u) => ({ ...moveEffect([u], from, to), mode: 'teleport' })),
        payload: {
          op: 'door',
          at: clock(),
          id: ctx.actionId,
          who: id,
          list,
          from,
          to,
          points,
          start,
          offset,
          feet,
          rank: claim.rank,
          obstruction,
          dice,
        },
      };
    },
    apply(ctx, { payload: v }) {
      events.push(v);
      if (v.obstruction) {
        collision = v;
        for (const id of v.list) b().harm(b().by(id), b().sum(v.dice), 'occupied');
      } else if (v.to !== home) {
        departed = v;
        for (const [i, id] of v.list.entries()) {
          const u = b().by(id);
          u.point = [...v.points[i]];
          u.escaped = false;
          u.sheltered = (v.to === gate && !h.situation.entryOpen) || h.situation.covered;
          u.dodge = false;
          u.shield = false;
          u.prone = false;
          u.revealed = id === B;
          h.hidden.delete(id);
        }
        b().record('return-to-room', v.id, v.to, v.list);
      } else {
        back = v;
        b().leave(v.list);
      }
    },
  });
  const state = () => ({
    at: clock(),
    people: team.map((id) => {
      const a = actor(id);
      return [
        id,
        at(id),
        a.hp,
        !!a.dead,
        !!a.stable,
        a.successes,
        a.failures,
        a.con || null,
        [...a.slots],
        a.temp,
      ];
    }),
    gems: [first, stone].map((k) => [k, at(k), holder(k)]),
  });
  const canLift = (id) => {
    if (
      !departed ||
      back ||
      local !== id ||
      at(id) !== at(stone) ||
      holder(stone) !== null ||
      !h.freeHand(id) ||
      !h.day.canLoad(id, stone)
    )
      return false;
    const u = b().by(id),
      point = defender.truth();
    return b().gap(u, point) <= 5 && b().eyes(u, { point });
  };
  const lift = action(
    'vigil-lift',
    reference,
    (o) => (canLift(o.actorId) && access.free(o.actorId) ? [{ item: stone, channel: 'free' }] : []),
    (ctx) => ({
      ok: true,
      apply: true,
      effects: [
        {
          kind: 'custody',
          entityId: stone,
          fromHolder: null,
          toHolder: ctx.actorId,
          at: at(ctx.actorId),
        },
      ],
    }),
    (ctx) => {
      h.held.get(ctx.actorId).push(stone);
      h.refresh();
      events.push({
        op: 'lift',
        at: clock(),
        id: ctx.actionId,
        who: ctx.actorId,
        zone: at(ctx.actorId),
      });
    },
  );
  const unit = (id) => b().by(id);
  function play(s, u) {
    const id = u.id;
    if (!able(id) || get().nextOwnTurnAt(id) > clock()) return;
    local = id;
    acting(id);
    s.sceneTurn(id, (v) => {
      if (back || collision) return null;
      if (!departed) return id === B ? find(v, jump.id) : null;
      const pick = find(v, lift.id);
      if (pick) return pick;
      const door = find(v, jump.id);
      if (door) return door;
      if (b().attached(u).length || !unit(id === B ? W : B).hp) return instruct(id, v);
      return null;
    });
    acting(null);
    local = null;
  }
  function visit(s, round) {
    const order = defender.release().order;
    const ids = { pilot: B, second: W };
    const pieces = order.flatMap((x) =>
      x.role === 'Sablewing'
        ? [b().boss]
        : x.role === 'Darkmantles'
          ? b().foes.slice(1)
          : ids[x.role]
            ? [unit(ids[x.role])]
            : [],
    );
    for (let pass = 0; pass < 30; pass++) {
      if (clock() >= nightAt) return 'night';
      const turn = round + pass;
      world(() => b().next(turn));
      for (const u of pieces) {
        if ((!departed && u.id !== B) || (!u.pc && !u.hp) || (departed && u.escaped)) continue;
        world(() => b().start(u));
        if (!u.pc) world(() => b().enemy(u));
        else if (u.hp) play(s, u);
        flush();
        if (collision) return 'collision';
        if (!departed) return 'unavailable';
        world(() => b().end(u));
        flush();
        if (back) return 'returned';
        if (
          !b().alive().length &&
          b()
            .present()
            .every((x) => x.actor.dead || (x.actor.stable && b().breathing(x)))
        )
          return 'stranded';
      }
      s.session.advanceTo(clock() + 6);
    }
    return 'bound';
  }
  const pending = (id) => !actor(id).hp && !actor(id).stable && !actor(id).dead;
  const aid = action(
    'vigil-aid',
    'XPHB:stabilizing-a-character',
    (o) =>
      local === o.actorId && [G, H].includes(local) && channelFree(local, 'main') && at(local) === home
        ? party.filter((k) => at(k) === home && pending(k)).map((patient) => ({ patient }))
        : [],
    (ctx) => ({
      ok: true,
      apply: true,
      payload: { die: random('medicine/' + ctx.actorId + '/' + ctx.attempt.patient, 20) },
    }),
    (ctx, { payload: { die } }) => {
      const p = actor(ctx.attempt.patient),
        mod = actor(ctx.actorId).p.mod.Medicine;
      if (die + mod >= 10) {
        p.stable = true;
        p.failures = p.successes = 0;
      }
      events.push({
        op: 'aid',
        id: ctx.actionId,
        at: clock(),
        who: ctx.actorId,
        patient: ctx.attempt.patient,
        mod,
        die,
      });
    },
  );
  function treat(s) {
    const order = defender.release().order;
    const f = faces(h.seed, 'guard'),
      mod = actor(H).p.stat[1];
    const list = [...order, { role: 'guard', index: 5, total: f + mod }]
      .sort((a, b) => b.total - a.total || a.index - b.index)
      .map((x) => ({ pilot: B, guide: G, second: W, guard: H })[x.role])
      .filter(Boolean);
    const when = back ?? collision;
    for (let i = 0; i < 6 && party.some((id) => at(id) === home && pending(id)); i++) {
      if (i) s.session.advanceTo(clock() + 6);
      for (const id of i ? list : list.slice(list.indexOf(when.who) + 1)) {
        if (at(id) !== home) continue;
        if (party.includes(id) && pending(id)) {
          const a = actor(id),
            die = random('dock/' + i + '/' + id, 20);
          world(() => a.deathSave({ die: () => die }));
          events.push({ op: 'save', at: clock(), who: id, die });
        }
        if (
          [H, G].includes(id) &&
          able(id) &&
          get().nextOwnTurnAt(id) <= clock() &&
          party.some((k) => pending(k) && at(k) === home)
        ) {
          local = id;
          s.sceneTurn(id, (v) => find(v, aid.id));
          local = null;
        }
      }
    }
    assert.ok(!party.some((id) => at(id) === home && pending(id)));
  }
  function conclude(s) {
    if (!back || at(stone) !== home || !party.includes(holder(stone))) return false;
    const carrier = holder(stone);
    assert.ok(able(carrier) && at(H) === home && holder(first) === H);
    const crew = team.every((id) => able(id) && at(id) === home) ? team : [H, carrier];
    s.session.advanceTo(Math.max(clock(), ...crew.map((id) => get().nextOwnTurnAt(id))));
    if (clock() >= nightAt) return false;
    s.journey(crew, 'square');
    for (const [id, item] of [
      [H, first],
      [carrier, stone],
    ]) {
      s.sceneTurn(id, (v) =>
        at(id) === 'vane' ? null : (find(v, 'move', (d) => d.to === 'vane') ?? find(v, 'dash')),
      );
      s.sceneTurn(id, (v) => find(v, 'install', (d) => d.item === item && d.channel === 'free'));
      assert.equal(at(item), 'vane');
      assert.equal(holder(item), null);
    }
    return true;
  }
  return {
    adapters: [defender.claim, consent, jump, lift, aid],
    defender,
    state,
    play,
    visit,
    conclude,
    treat,
    report: () => structuredClone({ ready, departed, back, collision, events }),
    eligible,
  };
}
