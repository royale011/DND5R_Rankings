import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { cove, track, zones, clear } from './dens_board.mjs';
import { lane } from './bearing_lane.mjs';
import { payments } from './contest_actions.mjs';
import { S, G, P, M, ref } from './signal_hail.mjs';
import { response } from './signal_messages.mjs';

const word = 'Healing Word',
  door = 'Dimension Door';
export const routes = [
  [cove, M],
  ...Array.from({ length: cove - 51 }, (_, k) => [k + 51, cove]).filter(
    ([i]) => ![51, 60, 98, 100, 101].includes(i),
  ),
]
  .filter(([a, b]) => Math.abs(a - b) > 1)
  .map(([a, b]) => ({ id: zones[a] + '>' + zones[b], from: zones[a], to: zones[b], sourceRef: ref }));
const group = (i) => (i <= 66 ? 0 : i < 80 ? 1 : i < M ? 2 : 3);
export function visible(i, j) {
  if (i === j || Math.abs(i - j) === 1) return true;
  if (group(i) !== group(j)) return false;
  if (i <= 66) return clear(track[i], track[j]);
  if (i < M && i >= 80) return lane(track[i], track[j], j);
  return Math.abs(i - j) <= 6;
}

export function responders(h, world, form, message) {
  const { at, clock, leaseFor, member, able, rule, channelFree } = h;
  const cfg = h.situation.signal,
    R = cfg.responder;
  const pilot = member(R),
    actor = pilot.actor,
    patient = member(S).actor;
  const roll = stream(h.seed),
    bark = [];
  const loc = (id) => zones.indexOf(at(id)),
    t = (id) => leaseFor(id);
  let withdrawn = false;
  let veiled = null,
    noise = null,
    helperProne = false,
    joined = false,
    arrived = false,
    known = null,
    seen = false,
    drag = false,
    prone = false,
    heading = null;
  let last = null,
    healed = null,
    spent = null,
    raised = null,
    carried = null;
  const gap = () => rule.distance(track[loc(R)], track[loc(S)]);
  const phase = () =>
    response({
      day: clock(),
      received: message.understood(R) ? message.cue().at : null,
      limit: message.order().limit,
      present: at(S) === 'cove' && at(R) === 'cove',
      joined,
      atMeeting: arrived,
      sawReturn: seen || withdrawn,
      lastSeen: known,
    });
  // This is the sole route from the referee's location to an aid decision.
  function sight() {
    const i = loc(R),
      j = loc(S);
    assert.ok(i >= 0 && j >= 0);
    if (!able(R) || !joined || withdrawn) return;
    if (known !== null && Math.abs(i - known) <= 1 && known !== j && !visible(i, j)) {
      bark.push({ op: 'empty', at: clock(), from: i, checked: known });
      withdrawn = true;
      return;
    }
    if (!visible(i, j)) return;
    if (able(S) && !prone) {
      if (!seen) bark.push({ op: 'moving', at: clock(), from: i, found: j });
      seen = true;
      return;
    }
    if (known !== j && !drag) {
      known = j;
      last = { at: clock(), from: i, found: j };
      bark.push({ op: 'sight', ...last });
    }
  }
  const ready = (o) => o.actorId === R && able(R) && !!t(R);
  const result = () => ({ ok: true, apply: true });
  const feet = h.action(
    'signal-rise',
    ref,
    (o) =>
      ready(o) && helperProne && t(R).movement - t(R).moved >= 15 ? [{ channel: 'movement' }] : [],
    result,
    (ctx) => {
      assert.equal(actor.p.speed, 30);
      t(R).moved += 15;
      helperProne = false;
      bark.push({ op: 'rise', at: clock(), id: ctx.actionId });
    },
  );
  const start = h.action(
    'signal-stand',
    ref,
    (o) =>
      o.actorId === S && prone && able(S) && t(S) && t(S).movement - t(S).moved >= 15
        ? [{ channel: 'movement' }]
        : [],
    result,
    (ctx) => {
      assert.equal(patient.p.speed, 30);
      t(S).moved += 15;
      prone = false;
      drag = false;
      bark.push({ op: 'stand', at: clock(), id: ctx.actionId });
    },
  );
  function cost(id, dir) {
    const i = loc(id);
    const charge = rule.cost(track[i], track[i + dir], t(id).diagonal ?? 0);
    return { feet: charge.feet * (id === R && drag ? 2 : 1), carry: charge.carry };
  }
  function go(id) {
    const i = loc(id);
    if (!heading || !t(id) || !able(id) || (id === S && prone) || (id === R && helperProne)) return [];
    return [-1, 1]
      .filter(
        (j) =>
          i + j >= 51 &&
          i + j <= cove &&
          t(id).moved + cost(id, j).feet <= t(id).movement &&
          !(id === R && !drag && i + j === known && i + j !== cove),
      )
      .map((j) => ({ channel: 'movement', to: zones[i + j] }));
  }
  const walk = h.action(
    'signal-step',
    ref,
    (o) => ([S, R].includes(o.actorId) ? go(o.actorId) : []),
    (ctx) => {
      const id = ctx.actorId;
      const dir = zones.indexOf(ctx.attempt.to) - loc(id);
      const effects = [h.moveEffect([id], at(id), ctx.attempt.to)];
      if (drag && id === R) {
        assert.ok(dir === 1 && loc(S) === loc(R) - 1);
        effects.push(h.moveEffect([S], at(S), at(R)));
      }
      return { ok: true, apply: true, effects, payload: { price: cost(id, dir), i: loc(id) } };
    },
    (ctx, { payload: p }) => {
      const id = ctx.actorId,
        leg = t(id);
      leg.moved += p.price.feet;
      leg.diagonal = p.price.carry;
      bark.push({
        op: 'step',
        who: id,
        at: clock(),
        id: ctx.actionId,
        from: p.i,
        to: zones.indexOf(ctx.attempt.to),
        price: p.price.feet,
        odd: p.price.carry,
        paid: leg.moved,
        cap: leg.movement,
        drag: id === R && drag,
      });
      if (id === R && ctx.attempt.to === zones[M]) arrived = true;
      if (drag) known = p.i;
    },
  );
  const bedside = () =>
    known !== null &&
    loc(S) === known &&
    visible(loc(R), known) &&
    gap() <= 5 &&
    !patient.hp &&
    !patient.dead;
  const stabilize = h.action(
    'signal-medicine',
    ref,
    (o) => (ready(o) && bedside() && !patient.stable && channelFree(R, 'main') ? [{}] : []),
    () => ({ ...result(), payload: roll('call/medicine/' + R, 20) }),
    (ctx, { payload: d }) => {
      const mod = actor.p.mod.Medicine;
      assert.ok(Number.isInteger(mod));
      if (d + mod >= 10) {
        patient.stable = true;
        patient.failures = patient.successes = 0;
      }
      bark.push({ op: 'medicine', at: clock(), id: ctx.actionId, mod, d, stable: patient.stable });
    },
  );
  const lift = h.action(
    'signal-carry',
    ref,
    (o) =>
      ready(o) &&
      bedside() &&
      loc(R) - 1 === known &&
      patient.stable &&
      !drag &&
      channelFree(R, 'main') &&
      h.freeHand(R)
        ? [{}]
        : [],
    result,
    (ctx) => {
      drag = true;
      carried = ctx.actionId;
      bark.push({ op: 'carry', at: clock(), id: ctx.actionId });
    },
  );
  function offers(o) {
    if (
      !message.order() ||
      !heading ||
      !ready(o) ||
      R !== P ||
      pilot.identity !== 'Bard' ||
      spent === t(R).token
    )
      return [];
    const entry =
      !joined &&
      phase() === 'go-meet' &&
      cfg.jump &&
      at(R) === 'cove' &&
      message.order().offset.every((v, k) => track[cove][k] + v === track[M][k]) &&
      rule.distance(track[cove], track[M]) <= 500;
    const leave =
      cfg.jump &&
      bedside() &&
      message.order().consent &&
      loc(R) !== cove &&
      rule.distance(track[cove], track[loc(R)]) <= 500;
    const heal =
      known !== null &&
      loc(S) === known &&
      visible(loc(R), known) &&
      gap() <= 60 &&
      !patient.hp &&
      !healed;
    const options = payments(pilot);
    if ((entry || leave) && actor.prepared.has(door)) {
      for (const g of pilot.sourceInventory) {
        if (g.resource !== door || g.printRef?.pointer !== '/spell/99' || !g.families?.includes('slot'))
          continue;
        const claim = { spell: door, grantId: g.grantId, route: 'slot' };
        for (const { cost } of pilot.io.enumerate({ actorId: R, claim }, pilot.io.snapshot())) {
          if (cost.duration === 6 && cost.rank === 4 && cost.channel === 'main')
            options.push({ channel: cost.channel, claim: { ...claim, rank: cost.rank } });
        }
      }
    }
    return options
      .filter(
        (q) =>
          channelFree(R, q.channel) &&
          ((q.claim.spell === word && heal && q.claim.rank === (cfg.heal ?? 1)) ||
            (q.claim.spell === door && (entry || leave) && q.claim.rank === 4)),
      )
      .map((q) => ({ ...q, to: q.claim.spell === word ? S : entry ? zones[M] : 'cove' }));
  }
  const magic = h.operation('signal-spell', ref, {
    propose: offers,
    precheck(o, d) {
      const option = offers(o).find(
        (q) =>
          q.to === d.to &&
          q.claim.spell === d.claim.spell &&
          q.claim.rank === d.claim.rank &&
          q.claim.grantId === d.claim.grantId,
      );
      assert.ok(option);
      return {
        channel: option.channel,
        duration: 0,
        occupancy: 0,
        turn: t(R).token,
        payment: { timing: 'start', claim: option.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && spent !== t(R).token);
      const dest = ctx.attempt.to;
      if (dest === S)
        return {
          ...result(),
          payload: {
            dice: Array.from({ length: ctx.attempt.claim.rank * 2 }, () => roll('call/heal', 4)),
            from: loc(R),
            target: loc(S),
          },
        };
      const pair = dest === 'cove';
      const passengers = pair ? [R, S] : [R];
      assert.ok(!pair || (bedside() && message.order().consent));
      const movements =
        at(R) === at(S) && pair
          ? [h.moveEffect(passengers, at(R), dest)]
          : passengers.map((w) => h.moveEffect([w], at(w), dest));
      return {
        ...result(),
        effects: movements.map((v) => ({ ...v, mode: 'teleport' })),
        payload: { from: loc(R), passengers, start: loc(S) },
      };
    },
    apply(ctx, { payload: p }) {
      spent = t(R).token;
      if (veiled && actor.con === 'Invisibility') actor.con = null;
      if (ctx.attempt.to === S) {
        const mod = actor.p.prime;
        if (!patient.dead)
          h.heal(
            patient,
            p.dice.reduce((x, y) => x + y, mod),
          );
        healed = ctx.actionId;
        bark.push({ op: 'heal', id: healed, at: clock(), ...p, mod, hp: patient.hp });
      } else {
        joined = arrived = true;
        bark.push({
          op: 'jump',
          id: ctx.actionId,
          at: clock(),
          ...p,
          to: zones.indexOf(ctx.attempt.to),
        });
        if (ctx.attempt.to === 'cove') {
          drag = false;
          known = cove;
        }
      }
    },
  });
  function move(v, id, dir) {
    heading = dir;
    // Walking offers are re-enumerated after every committed five feet.
    return (
      v.attempts.find((d) => d.adapterId === walk.id && d.to === zones[loc(id) + dir]) ??
      v.attempts.find((d) => d.adapterId === 'dash')
    );
  }
  const invisible = 'Invisibility';
  function cloakOptions(o) {
    if (
      !ready(o) ||
      pilot.identity !== 'Bard' ||
      !cfg.cloak ||
      !arrived ||
      !heading ||
      veiled ||
      at(R) !== zones[M] ||
      !channelFree(R, 'main') ||
      spent === t(R).token ||
      !actor.prepared.has(invisible)
    )
      return [];
    const g = pilot.sourceInventory.find(
      (x) => x.resource === invisible && x.families?.includes('slot'),
    );
    if (!g) return [];
    const claim = { spell: invisible, grantId: g.grantId, route: 'slot' };
    return pilot.io
      .enumerate({ actorId: R, claim }, pilot.io.snapshot())
      .filter((q) => q.cost.duration === 6 && q.cost.rank === 2 && q.cost.channel === 'main')
      .map(() => ({ target: R, claim: { ...claim, rank: 2 } }));
  }
  const cloak = h.operation('signal-conceal', ref, {
    propose: cloakOptions,
    precheck(o, d) {
      assert.ok(cloakOptions(o).some((q) => q.claim.grantId === d.claim.grantId && d.target === R));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: t(R).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && actor.con === invisible);
      return result();
    },
    apply(ctx) {
      spent = t(R).token;
      veiled = { id: ctx.actionId, at: clock(), until: clock() + 3600 };
      bark.push({ op: 'veil', ...veiled });
    },
  });
  const concealed = () => !!veiled && actor.con === invisible && clock() < veiled.until;
  const audible = (now, distance) => !!noise && noise.at === now && distance <= noise.range;
  const ashore = h.action(
    'signal-ashore',
    ref,
    (o) => {
      if (
        !ready(o) ||
        !drag ||
        loc(R) !== cove ||
        loc(S) !== cove - 1 ||
        t(R).moved + 10 > t(R).movement
      )
        return [];
      return [{ channel: 'movement' }];
    },
    () => ({ ...result(), effects: [h.moveEffect([S], at(S), 'cove')] }),
    (ctx) => {
      t(R).moved += 10;
      drag = false;
      known = cove;
      bark.push({ op: 'ashore', id: ctx.actionId, at: clock() });
    },
  );
  function act(s) {
    if (!able(R) || s.session.nextOwnTurnAt(R) > clock() || !message.order()) return;
    if (joined && at(R) === 'cove' && at(S) === 'cove' && !patient.hp && !patient.dead) {
      known = cove;
      heading = 1;
      s.sceneTurn(
        R,
        (v) =>
          v.attempts.find((d) => d.adapterId === magic.id && d.claim.spell === word) ??
          v.attempts.find((d) => d.adapterId === stabilize.id),
      );
      heading = null;
      return;
    }
    if (joined) sight();
    const state = phase();
    if (state === 'wait' || state === 'stand-down' || (joined && at(R) === 'cove' && !drag)) return;
    const entry = !joined,
      step = loc(R);

    let approach = state !== 'go-home' && !drag && !healed;
    // A responder stops at the appointment before undertaking a search.
    const meet = approach && !arrived;
    const find = (v, op) => v.attempts.find((d) => d.adapterId === op);
    const cast = (v, name) => v.attempts.find((d) => d.adapterId === magic.id && d.claim.spell === name);
    heading = approach ? -1 : 1;
    s.sceneTurn(R, (v) => {
      if (helperProne) return find(v, feet.id);
      if (entry && !joined && cfg.jump && cast(v, door)) return cast(v, door);
      if (known === cove && at(R) === 'cove') return;
      joined = true;
      sight();
      if (meet && arrived) return;
      if (known === null && arrived && phase() === 'keep-watch') return;
      if (!withdrawn && known !== null && loc(R) - 1 === known && loc(S) === known && patient.dead) {
        bark.push({ op: 'find-dead', at: clock(), from: loc(R), found: known });
        withdrawn = true;
      }
      if (seen || drag || healed || withdrawn) approach = false;
      if (!approach) {
        if (at(R) === 'cove') return drag ? (find(v, ashore.id) ?? find(v, 'dash')) : undefined;
        return move(v, R, 1);
      }
      if (find(v, cloak.id)) return find(v, cloak.id);
      if (known !== null) {
        if (cast(v, door) && cfg.extract) return cast(v, door);
        if (cast(v, word) && (!cfg.extract || !message.order().consent || !cfg.jump || gap() > 30))
          return cast(v, word);
        if (loc(R) - 1 === known) return find(v, stabilize.id) ?? find(v, lift.id);
      }
      if (loc(R) <= 60 && known === null) {
        withdrawn = true;
        bark.push({ op: 'limit', at: clock(), from: loc(R) });
        return;
      }
      if (loc(R) <= 51) return;
      return move(v, R, -1);
    });
    const row = s.turns().at(-1);
    if (concealed()) {
      const ds = [roll('call/steps', 6), roll('call/steps', 6)];
      noise = { at: clock(), ds, range: 5 * (ds[0] + ds[1]) };
      bark.push({ op: 'noise', ...noise });
    }
    bark.push({
      op: 'turn',
      who: R,
      at: clock(),
      state,
      from: step,
      to: loc(R),
      paid: row.moved,
      cap: row.movementBudget,
    });
    heading = null;
  }
  function fall() {
    if (!actor.hp) {
      helperProne = true;
      drag = false;
    }
    if (!patient.hp && !prone) {
      world(() => {
        if (form.read().state?.on) form.lost();
        prone = true;
      });
      bark.push({ op: 'down', at: clock(), i: loc(S) });
    }
  }
  function save(id, tick) {
    const a = member(id).actor;
    if (a.dead || a.stable || a.hp) return;
    const face = roll('call/save/' + id + '/' + tick, 20);
    world(() => {
      a.deathSave({ die: () => face });
      if (a.stable) a.successes = a.failures = 0;
    });
    bark.push({
      op: 'save',
      at: clock(),
      id,
      tick,
      face,
      hp: a.hp,
      stable: a.stable,
      dead: a.dead,
      fail: a.failures,
      success: a.successes,
    });
  }
  function flee(s) {
    if (!able(S) || at(S) === 'cove' || s.session.nextOwnTurnAt(S) > clock()) return;
    heading = 1;
    const from = loc(S);
    s.sceneTurn(S, (v) => {
      sight();
      if (prone) return v.attempts.find((d) => d.adapterId === start.id);
      if (!form.active()) {
        const shape = v.attempts.find((d) => d.adapterId === 'wing-shift');
        if (shape) {
          raised = clock();
          return shape;
        }
      }
      if (loc(S) === cove) return;
      return move(v, S, 1);
    });
    const row = s.turns().at(-1);
    bark.push({
      op: 'turn',
      who: S,
      at: clock(),
      from,
      to: loc(S),
      paid: row.moved,
      cap: row.movementBudget,
    });
    heading = null;
  }
  return {
    adapters: [magic, walk, start, stabilize, lift, ashore, feet, cloak],
    act,
    save,
    flee,
    fall,
    loc,
    joined: () => joined,
    sight,
    concealed,
    audible,
    prone: (id) => (id === S ? prone : helperProne),
    dragging: () => drag,
    scoutSeen: () => known !== null,
    read: () =>
      structuredClone({ bark, last, joined, arrived, healed, raised, carried, drag, prone, seen }),
  };
}
