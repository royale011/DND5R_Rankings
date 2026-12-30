import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { stream } from './contest_rounds.mjs';
import { forms } from './wing_form.mjs';
import { keepWatch } from './wing_watch.mjs';
import { source, clear, track, zones, door, beyond, cove, toFeet } from './dens_board.mjs';
import { pointAt, order } from './dens_inbound.mjs';
import { approach } from './treasury_approach.mjs';
import { way, hearing } from './treasury_track.mjs';
import { gate, recognizable } from './wing_memory.mjs';
const W = 'wizard',
  G = 'rogue';
const guards = [
  [52, 53],
  [52, 54],
  [53, 54],
  [54, 54],
  [54, 53],
  [55, 53],
  [54, 52],
].map(toFeet);
const spell = 'Dimension Door',
  ref = '5etools-src/data/spells/spells-xphb.json#/spell/99';
export function fieldTrip(h, world, recon) {
  const form = forms(h),
    watch = keepWatch(h, form, world);
  const { at, rule, clock, seed, leaseFor, channelFree, able } = h;
  const a = form.actor,
    random = stream(seed),
    plan = h.situation.wing;
  const exterior = approach(rule, seed, track.slice(door - 1).reverse(), cove - door);
  const lease = () => leaseFor(W),
    legs = [],
    hides = [],
    turns = [];
  let direction = -1,
    i = cove,
    dc = null,
    reason = null,
    join = null,
    picture = null,
    peek = null,
    boarding = false,
    jump = null;
  const seenNow = () => at(W) === zones[i] && form.active() && able(W);
  const hide = h.action(
    'wing-hide',
    source,
    (o) =>
      o.actorId === W &&
      lease() &&
      seenNow() &&
      !dc &&
      channelFree(W, 'main') &&
      ((i === cove && direction === -1) || (i === 45 && direction === 1 && !watch.visible(i)))
        ? [{}]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const key = direction === -1 ? 'inbound/cover' : 'outbound/cover';
      const mod = Math.max(5, 1 + (a.p.trained?.has?.('Stealth') ? a.p.pb : 0));
      const extra = form.canHide() ? 10 : 0;
      const dice = [random(key, 20)];
      if (i === 45 && watch.poison()) dice.push(random(key, 20));
      const total = Math.min(...dice) + mod + extra;
      if (total >= 15) dc = total;
      hides.push({ at: clock(), id: ctx.actionId, i, mod, extra, dice, dc });
    },
  );
  function observe() {
    const p = pointAt(i, true),
      incoming = direction < 0;
    if (i > door && i < cove) {
      const alert = exterior.visit(cove - i, clock(), incoming, dc, false);
      if (alert) reason = alert;
    }
    if (i <= door && i >= 51) {
      // The observer sees this part of the open, lit passage.
      for (const [j, g] of guards.entries()) {
        if (clear(g, p) && dc <= [11, 11, 11, 11, 14, 14, 16][j]) {
          reason = 'B6';
          break;
        }
      }
    }
    if (i <= beyond || join) watch.view(i);
    if (!join && i <= beyond && watch.visible(i)) {
      const faces = [random('inbound/hero', 20), random('inbound/hero', 20)],
        enemy = random('inbound/foe', 20);
      join = {
        at: clock(),
        i,
        faces,
        enemy,
        ...order(faces, enemy, plan.surprise ? 'surprise' : 'standard'),
      };
      dc = null;
    }
    if (incoming && i < beyond && rule.distance(p, gate) <= 120 && clear(p, gate)) {
      peek ??= i;
      if (recognizable(rule, p, gate)) {
        picture = { at: clock(), id: legs.at(-1)[2], i, owner: W, place: 'B13-entry' };
        direction = 1;
      }
    }
  }
  const step = () => rule.cost(pointAt(i, true), pointAt(i + direction, true), lease().diagonal ?? 0);
  const move = h.action(
    'wing-fly',
    source,
    (o) => {
      if (
        o.actorId !== W ||
        !lease() ||
        !seenNow() ||
        reason ||
        i + direction > cove ||
        i + direction < 3 ||
        (!dc && (i > 45 || (!join && direction < 0))) ||
        step().feet > lease().movement - lease().moved
      )
        return [];
      return [{ channel: 'movement', to: zones[i + direction] }];
    },
    () => ({ ok: true, apply: true, effects: [h.moveEffect([W], zones[i], zones[i + direction])] }),
    (ctx) => {
      const p = step(),
        t = lease();
      t.diagonal = p.carry;
      t.moved += p.feet;
      i += direction;
      legs.push([i, clock(), ctx.actionId, p.feet, p.carry, t.moved]);
      observe();
    },
  );
  function options(o) {
    if (
      !boarding ||
      jump ||
      o.actorId !== W ||
      at(W) !== zones[i] ||
      !lease() ||
      !able(W) ||
      !channelFree(W, 'main') ||
      !form.wizard ||
      form.active() ||
      a.temp ||
      !a.prepared.has(spell) ||
      rule.distance(track[i], track[cove]) > 500
    )
      return [];
    const m = h.member(W),
      g = m.sourceInventory.find(
        (x) =>
          x.resource === spell &&
          x.families?.includes('slot') &&
          x.printRef?.path + '#' + x.printRef?.pointer === ref,
      );
    if (!g) return [];
    const claim = { spell, grantId: g.grantId, route: 'slot' };
    const [cost] = m.io
      .enumerate({ actorId: W, claim }, m.io.snapshot())
      .map((v) => v.cost)
      .filter((v) => v.channel === 'main' && v.duration === 6)
      .sort((x, y) => x.rank - y.rank);
    return cost ? [{ to: 'cove', claim: { ...claim, rank: cost.rank } }] : [];
  }
  const back = h.operation('wing-return', ref, {
    propose: options,
    precheck(o, d) {
      assert.ok(options(o).some((x) => same(x, h.clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: lease().token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid);
      return {
        ok: true,
        apply: true,
        effects: [{ ...h.moveEffect([W], at(W), 'cove'), mode: 'teleport' }],
      };
    },
    apply(ctx) {
      jump = {
        at: clock(),
        id: ctx.actionId,
        rank: ctx.attempt.claim.rank,
        feet: rule.distance(track[i], track[cove]),
      };
    },
  });
  const speak = h.operation('wing-report', source, {
    propose: (o) =>
      o.actorId === W &&
      picture &&
      at(W) === 'cove' &&
      at('warlock') === 'cove' &&
      able(W) &&
      able('warlock') &&
      !form.active() &&
      !lease() &&
      !boarding
        ? [{ to: 'warlock' }]
        : [],
    precheck(o, d) {
      assert.ok(this.propose(o).length === 1 && d.to === 'warlock');
      return { channel: 'exclusive', duration: 6, payment: null };
    },
    resolve: () => ({ ok: true, apply: true }),
    apply(ctx) {
      picture.report = {
        when: clock(),
        id: ctx.actionId,
        to: 'warlock',
        claim: 'opening seen',
        bearing: null,
      };
    },
  });
  function run(s, first) {
    const mark = s.session.audit().length;
    const before = {
      hp: a.hp,
      slots: [...a.slots],
      wild: a.wild,
      speed: a.p.speed,
      save: a.p.save,
      identity: h.member(W).identity,
      known: [...a.prepared],
    };
    const rest = s
      .result()
      .restReceipts.filter((v) => v.actorId === W)
      .map((v) => [v.kind, v.at, v.completed, v.id]);
    assert.ok(rest.some((x) => x[0] === 'long-rest' && x[2]));
    const finish = (outcome) => {
      const events = s.session.audit().slice(mark);
      assert.deepEqual(s.session.assessment().executionFaults, []);
      return {
        outcome,
        before,
        rest,
        i,
        at: clock(),
        hp: a.hp,
        temp: a.temp,
        location: at(W),
        after: [...a.slots],
        wild: a.wild,
        focus: a.con || null,
        report: form.read(),
        told: recon.read().told,
        hides,
        legs,
        turns,
        join,
        jump,
        peek,
        picture,
        watch: watch.log,
        rankEligible: false,
        actions: events
          .filter((e) => e.type === 'completion' && [G, W].includes(e.actorId))
          .map((e) => [e.actionId, e.at, e.actorId, e.adapterId, e.channel, e.declaration.to ?? null]),
        spells: events
          .filter((e) => e.type === 'payment')
          .map((e) => [
            e.actionId,
            e.actorId,
            e.at,
            e.accepted,
            e.before[e.actorId].state.slots,
            e.after[e.actorId].state.slots,
          ]),
      };
    };
    s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(G)));
    s.execute(G, 'show-approach');
    form.enable();
    function use(op, test = () => true) {
      let used = false;
      s.sceneTurn(W, (v) => {
        if (used) return;
        const d = v.attempts.find((x) => x.adapterId === op && test(x));
        used = !!d;
        return d;
      });
      return used;
    }
    for (const t of way.slice(1)) assert.ok(use('move', (v) => v.to === t));
    if (plan.quiet) assert.ok(use('wing-quiet'));
    if (!use('wing-shift')) return finish('no-grant');
    assert.ok(!hearing(seed, at(W), 'probe').heard);
    for (const t of [...way].reverse().slice(1)) assert.ok(use('move', (v) => v.to === t));
    const fly = (target, landing) => {
      let n = 0;
      while (!reason && i !== target) {
        const finishEarly = target === 17 && !form.wizard && plan.continue;
        assert.ok(++n < 28);
        const from = i;
        s.sceneTurn(W, (v) => {
          if (reason || (!finishEarly && i === target && (target !== 17 || picture)) || (landing && join))
            return;
          return (
            v.attempts.find((x) => x.adapterId === move.id) ??
            v.attempts.find((x) => x.adapterId === 'dash')
          );
        });
        const t = s.turns().at(-1);
        turns.push([t.at, from, i, t.moved, t.movementBudget]);
        assert.ok(i !== from && clock() < first.night && form.active());
        if (finishEarly) break;
        if (target === 45 && i !== 45) {
          if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(W));
          watch.act(i, 1 + n);
          if (!a.hp) {
            reason = 'down';
            break;
          }
        }
      }
    };
    for (let n = 0; n < 2 && !dc; n++) assert.ok(use(hide.id));
    if (!dc) return finish('declined');
    fly(beyond, true);
    if (reason) return finish('seen-in-' + reason);
    assert.ok(join && join.i === beyond);
    if (!join.first) {
      s.session.advanceTo(s.session.nextOwnTurnAt(W));

      watch.act(i, 0);
    }
    if (form.active()) {
      fly(17, false);
      // The first glimpse is not enough. Use the unused part of that same
      // turn to look one square farther and turn back, then face pursuit.
      assert.ok(picture && i >= 17 && picture.at === join.at + 6);
      if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(W));
      watch.act(i, 1);
    }
    if (!a.hp) return finish('down');
    if (form.wizard) {
      if (form.active()) world(() => form.end());
      boarding = true;
      if (!use(back.id)) return finish('unavailable');
      boarding = false;
    } else {
      assert.ok(form.active());
      fly(45, false);
      if (reason) return finish(reason);
      if (watch.visible(i)) return finish('pursued');
      // The guards do not wade into the acid pool; finish at the last
      // dry position. Their next turn ends any remaining spore poison.
      if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(W));
      watch.act(i, watch.log.at(-1).round + 1);
      if (!a.hp) return finish('down');
      if (watch.visible(i)) return finish('pursued');
      for (let n = 0; n < 2 && !dc; n++) assert.ok(use(hide.id));
      if (!dc) return finish('outside-cover');
      fly(cove, false);
      if (reason) return finish('seen-out-' + reason);
      assert.ok(use('wing-revert'));
    }
    if (!picture) return finish('back-without-view');
    s.session.advanceTo(s.session.nextOwnTurnAt(W));
    s.execute(W, speak.id);
    return finish('reported');
  }
  return { adapters: [...form.adapters, hide, move, back, speak], run, active: form.active };
}
