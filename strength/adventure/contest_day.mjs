import { care } from './contest_aid.mjs';
// This referee owns only the continuation at B13. It neither creates a
// second party nor writes a card value. All jumps use the original adapter.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { contest, won } from './contest_rounds.mjs';
import { choose, apply, retreat, payments } from './contest_actions.mjs';
import { spot, loot, gem, scout, transport } from './reach_contact.mjs';
import { PAD } from './contest_space.mjs';

const ref = 'project:2D-B13-contest-v1';
const support = 'warlock',
  escort = 'cleric';
const check = (v, msg) => assert.ok(v, msg);
const budget = 12;

export function bindContest(h) {
  const {
    get,
    rule,
    clock,
    at,
    member,
    able,
    leaseFor,
    channelFree,
    day,
    seed,
    situation,
    cuts,
    operation,
    moveEffect,
  } = h;
  const { strategy, formation, focus, form, casualties = 'together' } = situation;
  assert.ok(['together', 'survivors'].includes(casualties));
  let replacement = null;
  assert.ok(['observe', 'escape', 'recover', 'clear'].includes(strategy));
  assert.ok(
    ['pair', 'team'].includes(formation) &&
      ['nearest', 'caster'].includes(focus) &&
      [true, false, 'prior'].includes(form),
  );
  let status = 'absent',
    battle = null,
    pilot = null,
    extra = null,
    ending = null,
    acting = null,
    queued = null,
    worldTask = null,
    started = null;
  const charges = [],
    party = [],
    shields = [],
    arrival = [];
  const reach = day.reach;
  const here = (id) => at(id) === spot;
  const current = () => reach.report().alert;
  const plus = formation === 'team';
  const reserve = (id) =>
    member(id)
      .actor.slots.slice(3)
      .reduce((n, x) => n + x, 0);
  const tape = () => battle?.reveal() ?? null;

  const succession = h.action(
    'recover-cargo',
    ref,
    (o) => {
      const id = o.actorId;
      return status === 'cleared' &&
        replacement === id &&
        id !== scout &&
        able(id) &&
        here(id) &&
        here(scout) &&
        member(scout).actor.dead &&
        channelFree(id, 'main') &&
        h.holder('B6-gem') === scout &&
        day.canLoad(id, 'B6-gem') &&
        h.freeHand(id)
        ? [{ item: 'B6-gem' }]
        : [];
    },
    (ctx) => ({
      ok: true,
      apply: true,
      effects: [{ kind: 'custody', entityId: 'B6-gem', fromHolder: scout, toHolder: ctx.actorId, at: spot }],
    }),
    () => h.refresh(),
  );
  const aid = care(h, { world, step, current: () => battle, charges });
  const turnEvent = operation('contest-event', ref, {
    world(ctx) {
      assert.ok(worldTask && worldTask.event === ctx.attempt.event && clock() === worldTask.at);
      return { ok: true, apply: true };
    },
    apply() {
      const w = worldTask;
      worldTask = null;
      w.effect();
    },
  });
  let serial = 0;
  function world(effect) {
    assert.ok(!worldTask);
    const session = get(),
      event = ++serial;
    worldTask = { event, at: clock(), effect };
    session.schedule({ at: clock(), adapterId: turnEvent.id, event, sourceRef: ref });
    session.advanceTo(clock());
    assert.equal(worldTask, null);
  }
  let request = false,
    shape = null;
  const transformation = operation('prepare-guard', ref, {
    propose: (o) => {
      if (
        !request ||
        o.actorId !== support ||
        !channelFree(support, 'main') ||
        shape ||
        at(support) !== 'cove' ||
        at(escort) !== 'cove' ||
        !able(escort) ||
        reserve(support) < 3 ||
        member(support).actor.con
      )
        return [];
      return payments(member(support))
        .filter((c) => c.claim.spell === 'Polymorph' && c.claim.rank === 4)
        .map((c) => ({ target: escort, claim: c.claim }));
    },
    precheck(o, d) {
      assert.ok(this.propose(o).some((q) => same(q.claim, d.claim) && d.target === q.target));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && request && ctx.actorId === support && member(support).actor.con === 'Polymorph');
      return { ok: true, apply: true };
    },
    apply(ctx) {
      assert.ok(!shape && member(escort).actor.temp === 0);
      shape = { caster: support, beneficiary: escort, at: clock(), until: clock() + 3600, id: ctx.actionId };
      member(escort).actor.temp = 168;
      charges.push([clock(), support, 'Polymorph', 4, 'main', ctx.actionId]);
    },
  });
  const tactical = operation('contest-action', ref, {
    propose: (o) => {
      if (acting !== o.actorId || !battle || won(battle.foes) || !hereOrFighting(acting) || !leaseFor(acting))
        return [];
      const cling = battle.attached(battle.by(acting));
      const command =
        cling.length &&
        channelFree(acting, 'main') &&
        retreat(strategy, battle.present(), h.holder(gem) === scout)
          ? { name: 'detach', target: cling[0].id, channel: 'main' }
          : choose(
              battle,
              battle.by(acting),
              member(acting),
              { form, bruised: true },
              channelFree(acting, 'main'),
              channelFree(acting, 'bonus'),
            );
      return command ? [{ ticket: leaseFor(acting).token, command }] : [];
    },
    precheck(o, d) {
      assert.ok(
        queued &&
          queued.id === o.actorId &&
          queued.ticket === d.ticket &&
          channelFree(o.actorId, queued.command.channel) &&
          same(queued.command, d.command),
      );
      assert.ok(this.propose(o).some((x) => same(x.command, d.command) && x.ticket === d.ticket));
      const { channel, claim } = queued.command;
      if (claim)
        assert.ok(payments(member(o.actorId)).some((v) => v.channel === channel && same(v.claim, claim)));
      return {
        channel,
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: claim ? { timing: 'start', claim } : null,
      };
    },
    resolve(ctx) {
      assert.ok(queued && queued.ticket === ctx.attempt.ticket && queued.id === ctx.actorId);
      assert.ok(!queued.command.claim || ctx.paid);
      return { ok: true, apply: true };
    },
    apply(ctx) {
      const { command } = queued;
      assert.equal(ctx.actorId, queued.id);
      const cast = command.claim;
      if (cast) charges.push([clock(), ctx.actorId, cast.spell, cast.rank, command.channel, ctx.actionId]);
      if (command.channel === 'bonus') member(ctx.actorId).actor.bonus = false;
      apply(battle, battle.by(ctx.actorId), command);
      queued = null;
    },
  });
  // Reverse only an actual interrupted lower approach; the hero pays for
  // every traversed square again. No new physical exit during fighting.
  const rejoin = h.action(
    'return-from-stop',
    ref,
    (o) => {
      const cut = cuts.lookup(at(o.actorId)),
        t = leaseFor(o.actorId);
      if (!t || !cut || cut.from !== spot || o.actorId !== scout || status !== 'cleared') return [];
      return rule.walk([...cut.cells].reverse()).feet <= t.movement - t.moved
        ? [{ channel: 'movement' }]
        : [];
    },
    (ctx) => {
      const from = at(scout),
        p = cuts.lookup(from);
      check(status === 'cleared' && p.from === spot && ctx.actorId === scout);
      const cost = rule.walk([...p.cells].reverse()).feet;
      return { ok: true, apply: true, effects: [moveEffect([scout], from, spot)], payload: { cost } };
    },
    (_, r) => {
      leaseFor(scout).moved += r.payload.cost;
    },
  );
  function shield(id, name) {
    const m = member(id),
      a = m.actor;
    // Actor.can(offTurn) and pay are the native reaction path. Restrict
    // the trigger to an incoming hit and retain one way out.
    if (name !== 'Shield' || a.p.cls !== 'Wizard' || !a.react || !a.prepared.has(name) || !h.freeHand(id))
      return false;
    if (
      !m.sourceInventory.some(
        (g) => g.resource === name && g.printRef?.pointer === '/spell/304' && g.families?.includes('slot'),
      )
    )
      return false;
    const price = a.can(name, 0, { offTurn: true, adventureFamily: 'slot' });
    if (!price || price[0] !== 'slot' || (price[1] >= 4 && reserve(id) <= 1)) return false;
    const prior = a.slotTurn,
      before = a.slots[price[1] - 1];
    assert.ok(before > 0 && a.pay(name, price));
    a.react = false;
    a.slotTurn = prior;
    assert.equal(a.slots[price[1] - 1], before - 1);
    shields.push([clock(), id, price[1]]);
    return true;
  }
  function report() {
    return structuredClone({
      strategy,
      formation,
      focus,
      form,
      pilot,
      extra,
      arrival,
      shape,
      casualties,
      replacement,
      aid: aid.ledger,
      status,
      ending,
      started,
      charges,
      shields,
      combat: tape(),
    });
  }
  const failed = (reason) => {
    status = 'pending';
    ending = { at: clock(), reason };
    h.missing('B13: ' + reason);
    return false;
  };
  function depart(id) {
    return id === pilot ? (replacement ? null : scout) : escort;
  }
  function paidReturn(v, id) {
    const companion = depart(id);
    return v.attempts
      .filter((d) => d.adapterId === transport && d.to === 'cove' && d.companion === companion)
      .sort((a, b) => a.rank - b.rank)[0];
  }
  function step(s, id, policy) {
    if (!able(id) || s.session.nextOwnTurnAt(id) >= h.nightAt) return false;
    s.sceneTurn(id, policy);
    return true;
  }
  function hereOrFighting(id) {
    return at(id) !== 'cove' && able(id);
  }
  function instruct(id, v) {
    assert.equal(queued, null);
    const ticket = v.attempts.find((d) => d.adapterId === tactical.id);
    if (ticket) queued = { id, ticket: ticket.ticket, command: ticket.command };
    return ticket;
  }
  function stopForms() {
    for (const u of battle.heroes)
      if (u.form) {
        const source = battle.by(u.source);
        if (source.actor.con === 'Polymorph') source.actor.con = '';
      }
    battle.release();
  }
  function player(s, u) {
    const b = battle,
      id = u.id;
    const wants = () => retreat(strategy, b.present(), h.holder(gem) === scout);
    let acted = false,
      flee = false;
    acting = id;
    const granted = step(s, id, (v) => {
      if ((!here(id) && at(id) === 'cove') || won(b.foes) || flee) return null;
      if (wants() && (id === pilot || id === extra)) {
        const friend = b.by(depart(id));
        const ticket = paidReturn(v, id);
        if (
          ticket &&
          friend.hp &&
          b.distance(u, friend) <= 5 &&
          !b.attached(u).length &&
          !b.attached(friend).length &&
          !friend.form &&
          b.breathing(u)
        ) {
          flee = true;
          return ticket;
        }
      }
      if (
        id === pilot &&
        !wants() &&
        strategy === 'recover' &&
        b.breathing(u) &&
        !b.attached(u).some((v) => v.covers)
      ) {
        const pull = v.attempts.find((d) => d.adapterId === 'draw-sapphire');
        if (pull) return pull;
      }
      if (id === scout && !u.form) {
        const pick = v.attempts.find((d) => d.adapterId === 'take' && d.item === gem && d.channel === 'free');
        if (pick) return pick;
      }
      if (acted && !channelFree(id, 'main') && !channelFree(id, 'bonus')) return null;
      acted = true;
      return instruct(id, v);
    });
    acting = null;
    if (!granted) return;
    assert.ok(!queued);
    if (flee) {
      assert.ok(at(id) === 'cove' && at(depart(id)) === 'cove');
      b.leave([id, depart(id)]);
    }
  }
  function fight(s, alert) {
    const crew = {};
    for (const { id, role } of party) {
      const cut = cuts.lookup(at(id));
      const point = cut?.point ?? (here(id) ? PAD[role] : h.coords[at(id)]);
      assert.ok(point && able(id));
      crew[role] = { actor: member(id).actor, id, point, sheltered: here(id) };
      if (role === 'guard' && shape) {
        assert.ok(
          member(support).actor.con === 'Polymorph' && member(id).actor.temp === 168 && clock() < shape.until,
        );
        crew[role].form = 'ape';
        crew[role].source = support;
      }
    }
    const time = Math.max(clock(), ...party.map((x) => s.session.nextOwnTurnAt(x.id)));
    started = {
      at: time,
      trigger: alert.at,
      actors: party.map((p) => ({ ...p, at: at(p.id), ready: s.session.nextOwnTurnAt(p.id) })),
    };
    const b = (battle = contest({ seed, entry: alert, crew, rule, focus, offTurn: shield, heal: h.heal }));
    status = 'fighting';
    reach.battle(true);
    const order = b.order.flatMap((d) =>
      d.role === 'Darkmantles'
        ? b.foes.slice(1)
        : d.role === 'Sablewing'
          ? [b.boss]
          : [b.by(crew[d.role].id)],
    );
    for (let k = 0; k < budget; k++) {
      const now = time + k * 6;
      if (now >= h.nightAt) return failed('night before the next turn');
      s.session.advanceTo(now);
      b.next(k + 1);
      let last = -1;
      for (const u of order) {
        if (u.escaped || (!u.pc && !u.hp)) continue;
        if (won(b.foes) || !b.present().length) break;
        last = order.indexOf(u);
        world(() => b.start(u));
        if (u.pc && u.hp) player(s, u);
        else if (!u.pc) world(() => b.enemy(u));
        world(() => b.end(u));
        assert.equal(clock(), now);
        if (!b.alive().length && b.present().length)
          return failed('last participant down, no confirmed extraction');
      }
      if (won(b.foes)) {
        status = 'cleared';
        world(stopForms);
        ending = { reason: 'all defenders defeated', at: clock() };
        if (!aid.recover(s, order, order.slice(last + 1))) {
          if (
            casualties === 'survivors' &&
            member(scout).actor.dead &&
            here(scout) &&
            here(pilot) &&
            party.every((p) => p.id === scout || able(p.id))
          ) {
            replacement = pilot;
          } else return failed('victory, unconfirmed casualty recovery');
        }
        return true;
      }
      if (!b.present().length) {
        status = 'withdrew';
        ending = { at: clock(), reason: 'all travellers back' };
        return true;
      }
    }
    return failed('round limit');
  }
  function collect(s) {
    const collector = replacement ?? scout;
    if (h.holder(gem) === collector) return true;
    const find = (id, name, filter = () => true) =>
      step(s, id, (v) => v.attempts.find((a) => a.adapterId === name && filter(a)));
    if (replacement) {
      find(replacement, 'recover-cargo');
      if (h.holder('B6-gem') !== replacement) return false;
      const hand = reach.report().hand;
      if (hand && !hand.ended && clock() < hand.until) s.session.advanceTo(hand.until);
    }
    if (cuts.lookup(at(collector))) find(collector, 'return-from-stop');
    if (!here(collector)) return false;
    if (reach.report().hand && !reach.report().hand.ended && h.holder(gem) === 'sapphire-hand') {
      find(pilot, 'draw-sapphire');
    }
    if (at(gem) === spot) find(collector, 'take', (d) => d.item === gem && d.channel === 'free');
    if (h.holder(gem) === collector) return true;
    // Same floor path, now walked from safety. No reward for killing the
    // residents without going to an actually accessible object.
    const list = ['B13-cover', loot, 'collect', 'B13-cover', spot];
    let cursor = 0;
    while (cursor < list.length) {
      const before = cursor;
      if (
        !step(s, collector, (v) => {
          const next = list[cursor];
          const offer = v.attempts.find((d) =>
            next === 'collect'
              ? d.adapterId === 'take' && d.item === gem && d.channel === 'free'
              : d.adapterId === 'move' && d.to === next,
          );
          if (offer) cursor++;
          return offer;
        }) ||
        before === cursor
      )
        return false;
    }
    return h.holder(gem) === collector && here(collector);
  }
  function travellers(ids) {
    return ids.filter((id) => !(replacement && id === scout));
  }
  function proceed(s) {
    const alert = current();
    if (!pilot || strategy === 'observe') return;
    if (alert) {
      if (!fight(s, alert)) return;
      if (status === 'cleared') {
        if (party.some((x) => !able(x.id) && !(replacement && x.id === scout)))
          return failed('victory, companion still needs help');
        if (!collect(s)) return failed('victory, pickup not completed');
      }
    }
    if (shape && member(support).actor.con === 'Polymorph') {
      world(() => {
        member(support).actor.con = '';
        member(escort).actor.temp = 0;
        shape.dismissed = clock();
      });
    }
    for (const id of [extra, pilot].filter(Boolean)) {
      if (!here(id)) continue;
      if (
        !step(s, id, (v) => paidReturn(v, id)) ||
        at(id) !== 'cove' ||
        (depart(id) && at(depart(id)) !== 'cove')
      )
        return failed('return incomplete');
    }
    if (travellers(party.map((p) => p.id)).some((id) => at(id) !== 'cove'))
      return failed('travellers separated');
  }
  return {
    report,
    proceed,
    travellers,
    courier: () => replacement ?? scout,
    active: () => status === 'fighting' || status === 'cleared' || status === 'withdrew',
    delay: () => strategy !== 'observe' && !!current(),
    returnEdges: cuts.edges
      .filter((e) => e.from === spot)
      .map((e) => ({ from: e.to, to: spot, id: e.to + '>' + spot, sourceRef: ref })),
    adapters: [succession, turnEvent, tactical, rejoin, transformation, aid.help, aid.healing],
    prepare(s, id, second) {
      if (!plus || !second || form !== 'prior' || !s.view(second.id).observation.visible.coveDay.survey)
        return;
      assert.ok([id, second.id].includes(support));
      request = true;
      try {
        step(s, support, (v) => v.attempts.find((t) => t.adapterId === transformation.id));
      } finally {
        request = false;
      }
      assert.ok(shape, 'unaffordable announced pre-cast');
    },
    add(s, id, second) {
      assert.ok(!pilot && here(id) && here(scout));
      pilot = id;
      party.push({ id, role: 'pilot' }, { id: scout, role: 'guide' });
      arrival.push({ id, partner: scout, at: clock(), caster: PAD.pilot, companion: PAD.guide });
      if (!plus || !second) return true;
      const who = second.id;
      if (
        who === pilot ||
        at(who) !== 'cove' ||
        at(escort) !== 'cove' ||
        !s.view(who).observation.visible.coveDay.survey
      )
        return true;
      const consent = s.view(escort).attempts.find((d) => d.adapterId === 'offer-passage' && d.to === who);
      if (!consent) return true;
      s.execute(escort, consent);
      if (
        !step(s, who, (v) =>
          v.attempts.find(
            (d) =>
              d.adapterId === transport &&
              d.to === spot &&
              d.rank === second.pay[0] &&
              d.companion === escort,
          ),
        )
      )
        return false;
      if (!here(who) || !here(escort)) return failed('second jump interrupted');
      extra = who;
      party.push({ id: who, role: 'second' }, { id: escort, role: 'guard' });
      arrival.push({ id: who, partner: escort, at: clock(), caster: PAD.second, companion: PAD.guard });
      const again = s.view(escort).attempts.find((d) => d.adapterId === 'offer-passage' && d.to === who);
      if (!again) return failed('missing second return agreement');
      s.execute(escort, again);
      return true;
    },
  };
}
