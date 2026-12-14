import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { dd, payments } from './contest_actions.mjs';
import { footprint, PAD, ring, close } from './contest_space.mjs';
import { dispatch, command } from './split_options.mjs';
import { gems } from './harbor.mjs';
const anchor = 'B13-entry',
  pile = 'B13-hoard';
const source = '5etools-src/data/spells/spells-xphb.json#/spell/99';
const local = 'project:2D-agreed-contingency';
const cabin = { pilot: [375, 470, 0], second: [380, 465, 0] };
const difference = (a, b) => b.map((n, i) => n - a[i]);
const assign = (who, point) => ({ id: who, point });

export function blocked(point, units) {
  return units.some(
    (u) => !u.escaped && (u.hp > 0 || (u.pc && !u.actor.dead)) && footprint(u).some((t) => close(t, point)),
  );
}

export function bindReturn(h, rally, access) {
  const { at, clock, able, holder, day, member, leaseFor, channelFree, rule, operation, action, moveEffect } =
    h;
  const { rescue: plan = 'courier', delay = 6 } = h.situation;
  assert.ok(['stay', 'courier', 'aid', 'fetch', 'risk'].includes(plan) && [6, 18].includes(delay));
  let mission = null,
    current = null,
    willing = null;
  const ledger = [];
  const b = access.current;
  const log = (key, data) => ledger.push({ at: clock(), key, ...data });
  function waiting() {
    const first = rally.first;
    if (!first || ['stay', 'courier'].includes(plan) || mission || rally.crew().length === 4) return false;
    if (plan === 'fetch' && first.objects.length === 2) return false;
    return first.remaining >= (plan === 'risk' ? 1 : 2) && clock() < first.at + delay + 6;
  }
  function choice(s, id) {
    const first = rally.first,
      seen = rally.view(s);
    const o = s.view(id).observation;
    const learned = o.visible.coveDay.reach.inspection;
    const outbound = {
      plan,
      elapsed: clock() - first.at,
      delay,
      cargo: first.objects.length,
      credentials: !!o.visible.coveDay.survey && o.own.state.prepared.includes(dd),
      slots: o.own.state.slots.slice(3).reduce((x, y) => x + y, 0),
      knownPile: !!learned && learned.actor === id && learned.finding === 'loose' && learned.at < first.at,
    };
    // Sending the two jewels does not prevent the remaining caster trying
    // to help. The courier may no longer be counted as a missing traveller.
    outbound.missing = seen.team.length + rally.report().trips.length < 4;
    const intent = dispatch(outbound);
    log('check', { id, seen, inputs: outbound, intent });
    return intent;
  }
  const patient = (id) => b().by(id);
  function meet(w) {
    const u = patient(mission.id),
      v = patient(w);
    return (
      v &&
      u &&
      u !== v &&
      !v.escaped &&
      !u.escaped &&
      !!v.hp &&
      !!u.hp &&
      !v.form &&
      at(w) === anchor &&
      at(u.id) === anchor &&
      b().distance(u, v) <= 5 &&
      b().eyes(u, v) &&
      b().eyes(v, u) &&
      !b().attached(v).length &&
      !b().attached(u).length &&
      b().breathing(v) &&
      b().breathing(u)
    );
  }
  function show(s) {
    const u = patient(mission.id);
    return s.id !== u.id && !s.escaped && at(s.id) === anchor && at(u.id) === anchor && b().eyes(u, s);
  }
  function prices(id) {
    const m = member(id),
      snapshot = m.io.snapshot();
    const options = [];
    for (const g of m.sourceInventory) {
      if (
        g.resource !== dd ||
        !g.families?.includes('slot') ||
        g.printRef?.pointer !== '/spell/99' ||
        g.printRef?.sha256 !== '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7'
      )
        continue;
      const claim = { spell: dd, grantId: g.grantId, route: 'slot' };
      for (const q of m.io.enumerate({ actorId: id, claim }, snapshot)) {
        if (q.cost.duration === 6 && q.cost.channel === 'main') options.push({ ...claim, rank: q.cost.rank });
      }
    }
    return options.sort((x, y) => x.rank - y.rank);
  }
  function jumpOffers(o) {
    const id = o.actorId;
    if (
      current !== id ||
      mission?.id !== id ||
      !able(id) ||
      !channelFree(id, 'main') ||
      !b().breathing(patient(id)) ||
      b().attached(patient(id)).length ||
      h.load(id) > h.strength(id) * 15
    )
      return [];
    const going = mission.state === 'outbound';
    if (!going && mission.state !== 'inside') return [];
    const friend =
      !going && willing && meet(willing) && h.load(willing) <= h.strength(willing) * 15 ? willing : null;
    const claim = prices(id)[0];
    if (
      !claim ||
      (going && o.own.state.slots.slice(3).reduce((x, y) => x + y, 0) < (plan === 'risk' ? 1 : 2))
    )
      return [];
    return [{ claim, to: going ? mission.to : 'cove', friend }];
  }
  const jump = operation('split-jump', source, {
    propose: jumpOffers,
    precheck(o, d) {
      assert.ok(jumpOffers(o).some((t) => same(t, h.clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid);
      const id = ctx.actorId,
        u = patient(id),
        to = ctx.attempt.to,
        inward = to !== 'cove';
      const ids = ctx.attempt.friend ? [id, ctx.attempt.friend] : [id];
      if (ids.length === 2) assert.ok(!inward && meet(ids[1]) && ids[1] === willing);
      const target = inward ? mission.point : cabin[u.role];
      const from = inward ? cabin[u.role] : u.point;
      const offset = difference(from, target),
        feet = rule.span(offset);
      assert.ok(feet <= 500 && at(id) === (inward ? 'cove' : mission.to));
      const obstructed = inward && blocked(target, b().units);
      const occupants = inward
        ? b()
            .units.filter((v) => !v.escaped && (v.hp > 0 || (v.pc && !v.actor.dead)))
            .map((t) => [t.id, t.point, !!t.form])
        : [];
      const distance = ids.length === 2 ? b().distance(patient(ids[0]), patient(ids[1])) : null;
      assert.ok(distance === null || distance <= 5);
      const rolls = obstructed ? b().dice('split-occupied', 4, 6) : [];
      return {
        ok: true,
        apply: true,
        effects: obstructed ? [] : ids.map((w) => ({ ...moveEffect([w], at(w), to), mode: 'teleport' })),
        payload: { ids, offset, feet, to, obstructed, rolls, distance, occupants },
      };
    },
    apply(ctx, { payload: v }) {
      const u = patient(ctx.actorId);
      h.hidden.delete(u.id);
      log('jump', { ...v, id: ctx.actionId, rank: ctx.attempt.claim.rank });
      b().record('split', v.to, v.ids, v.obstructed);
      if (v.obstructed) {
        b().harm(u, b().sum(v.rolls), 'occupied');
        mission.state = 'blocked';
        return;
      }
      if (v.to !== 'cove') {
        assert.ok(u.escaped);
        u.escaped = false;
        u.point = [...mission.point];
        u.sheltered = v.to === anchor;
        mission.state = 'inside';
        mission.arrival = clock();
        b().record('rejoined', u.id, u.point);
      } else {
        b().leave(v.ids);
        mission.state = 'back';
        mission.returned = clock();
        mission.passengers = [...v.ids];
      }
      for (const id of v.ids) day.moved(id);
    },
  });
  const act = (o, ch = 'main') =>
    current === o.actorId &&
    o.actorId === mission?.id &&
    mission?.state === 'inside' &&
    channelFree(o.actorId, ch);
  const word = operation('split-word', 'XPHB:healing-word', {
    propose(o) {
      if (
        !act(o, 'bonus') ||
        !['aid', 'risk'].includes(plan) ||
        mission.healed ||
        !b().breathing(patient(o.actorId))
      )
        return [];
      const claim = payments(member(o.actorId))
        .filter((x) => x.claim.spell === 'Healing Word')
        .sort((a, v) => a.claim.rank - v.claim.rank)[0]?.claim;
      if (!claim) return [];
      const target = b().heroes.find(
        (v) => show(v) && !v.hp && !v.actor.dead && b().distance(patient(o.actorId), v) <= 60,
      );
      return target ? [{ target: target.id, claim }] : [];
    },
    precheck(o, d) {
      assert.ok(this.propose(o).some((x) => same(x, h.clean(d))));
      return {
        channel: 'bonus',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      const v = patient(ctx.attempt.target);
      assert.ok(ctx.paid && show(v) && !v.actor.dead && !v.hp);
      return {
        ok: true,
        apply: true,
        payload: { dice: b().dice('split-word', 2 * ctx.attempt.claim.rank, 4) },
      };
    },
    apply(ctx, { payload }) {
      const target = ctx.attempt.target,
        who = member(ctx.actorId);
      const hp = h.heal(member(target).actor, b().sum(payload.dice) + who.actor.p.prime);
      assert.ok(hp > 0);
      who.actor.bonus = false;
      mission.healed = target;
      access.charges.push([
        clock(),
        ctx.actorId,
        'Healing Word',
        ctx.attempt.claim.rank,
        'bonus',
        ctx.actionId,
      ]);
      log('heal', { target, hp, rolls: payload.dice, action: ctx.actionId });
      b().record('action', ctx.actorId, 'Healing Word', target, ctx.attempt.claim.rank);
      b().record('heal', target, payload.dice, 0, hp);
    },
  });
  const stabilize = action(
    'split-stabilize',
    local,
    (o) => {
      if (!act(o) || !['aid', 'risk'].includes(plan) || mission.helped || mission.healed) return [];
      const t = b().heroes.find(
        (v) => show(v) && !v.hp && !v.actor.dead && !v.actor.stable && b().distance(patient(current), v) <= 5,
      );
      return t ? [{ target: t.id }] : [];
    },
    (ctx) => ({
      ok: true,
      apply: true,
      payload: {
        face: b().roll('split-medicine', 20),
        mod: member(ctx.actorId).actor.p.mod.Medicine - b().tired(patient(current)),
      },
    }),
    (ctx, { payload: { face, mod } }) => {
      mission.helped = ctx.attempt.target;
      b().record('rescue-check', ctx.actorId, mission.helped, face, mod);
      const v = member(mission.helped).actor;
      if (face + mod >= 10) {
        v.stable = true;
        v.failures = v.successes = 0;
      }
      log('medicine', { face, mod, target: mission.helped, stable: v.stable, action: ctx.actionId });
    },
  );
  const entrusted = action(
    'split-transfer',
    local,
    (o) => {
      if (!act(o) || plan !== 'fetch' || !h.freeHand(current)) return [];
      const t = b().heroes.find(
        (v) =>
          show(v) && !v.hp && b().distance(patient(current), v) <= 5 && gems.some((k) => holder(k) === v.id),
      );
      if (!t) return [];
      return gems
        .filter((k) => holder(k) === t.id && day.canLoad(current, k))
        .map((item) => ({ item, from: t.id }));
    },
    (ctx) => ({
      ok: true,
      apply: true,
      effects: [
        {
          kind: 'custody',
          entityId: ctx.attempt.item,
          fromHolder: ctx.attempt.from,
          toHolder: ctx.actorId,
          at: anchor,
        },
      ],
    }),
    (ctx) => {
      h.refresh();
      b().record('handover', ctx.actorId, ctx.attempt.from, ctx.attempt.item);
      log('transfer', { item: ctx.attempt.item, from: ctx.attempt.from, action: ctx.actionId });
    },
  );
  // A conscious adjacent passenger uses their own action to accept the
  // emergency lift. Earlier consent to a different caster is never reused.
  const accept = action(
    'split-accept',
    local,
    (o) =>
      mission?.state === 'inside' &&
      !willing &&
      member(mission.id)
        .actor.slots.slice(3)
        .some((n) => n > 0) &&
      o.actorId !== mission.id &&
      channelFree(o.actorId, 'main') &&
      meet(o.actorId)
        ? [{ to: mission.id }]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      willing = ctx.actorId;
      b().record('volunteer', ctx.actorId, mission.id);
      log('accept', { who: willing, action: ctx.actionId });
    },
  );
  const detach = action(
    'split-detach',
    local,
    (o) => {
      if (!act(o)) return [];
      const t = b().attached(patient(o.actorId))[0];
      return t ? [{ foe: t.id }] : [];
    },
    () => ({ ok: true, apply: true }),
    (ctx) => {
      access.detach(ctx.actorId, ctx.attempt.foe);
      log('detach', { action: ctx.actionId });
    },
  );
  function start(s, u) {
    const first = rally.first;
    if (
      !first ||
      ['stay', 'courier'].includes(plan) ||
      mission ||
      u.id !== first.caster ||
      clock() < first.at + delay ||
      !able(u.id)
    )
      return false;
    const goal = choice(s, u.id);
    if (!['pad', 'pile'].includes(goal)) {
      mission = { id: u.id, state: 'stayed', reason: goal };
      return false;
    }
    mission = {
      id: u.id,
      state: 'outbound',
      to: goal === 'pile' ? pile : anchor,
      point: [...(goal === 'pile' ? ring : PAD[u.role])],
      decided: clock(),
    };
    return true;
  }
  function play(s, u, inward) {
    current = u.id;
    access.acting(u.id);
    let returning = false;
    access.step(s, u.id, (v) => {
      if (returning || mission.state === 'blocked') return null;
      const opts = v.attempts.filter(
        (d) => d.adapterId !== 'take' || (b().eyes(u, assign(gems[1], ring)) && at(gems[1]) === pile),
      );
      if (mission.state === 'outbound') {
        const offer = opts.find((x) => x.adapterId === 'split-jump');
        if (!offer) mission.state = 'denied';
        return offer;
      }
      const move = command({
        here: mission.to === pile ? 'pile' : 'pad',
        approach: inward,
        attempts: opts,
        freed: holder(gems[1]) === current,
        already: mission.helped,
        healed: mission.healed,
      });
      if (move?.adapterId === 'split-jump') returning = true;
      return move ?? (!inward && mission.state === 'inside' ? access.instruct(u.id, v) : null);
    });
    current = null;
    access.acting(null);
    if (returning && mission.state === 'back') rally.arrived(s, mission.passengers);
  }
  return {
    adapters: [jump, word, stabilize, entrusted, accept, detach],
    waiting,
    start,
    play,
    has: (id) => mission?.state === 'inside' && mission.id === id,
    report: () => structuredClone({ plan, delay, ledger, mission }),
  };
}
