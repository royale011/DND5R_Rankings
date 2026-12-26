// The second gem travels with the actor in the existing AdventureSession.
// Northbound steps use the same local time as B13 and the other traveller.
import assert from 'node:assert/strict';
import { watchExit, returnPost } from './dens_guards.mjs';
import { stream } from './contest_rounds.mjs';
import { stone, B, gate } from './vigil_knowledge.mjs';
import { acid, track, source, zones, mouth, near, footprint, clear, lane } from './dens_board.mjs';
import { pursue, watchmen } from './dens_foes.mjs';
export const flame = 'dens-sconce';
const fungus = 'Dens';
const find = (v, id, test = () => true) => v.attempts.find((x) => x.adapterId === id && test(x));
export function withdrawal(h, access, rider, defender) {
  const { clock, at, member, holder, able, rule, action, channelFree, leaseFor } = h;
  const { current: b, world, flush, acting } = access;
  const cfg = h.situation.dens;
  const rand = stream(h.seed);
  let active = false,
    turnId = null,
    safe = null,
    hazardUsed = null,
    lightUntil = null;
  let halt = null,
    pounce = null;
  const reactions = new Set(),
    stamps = [],
    memory = new Map();
  const unit = () => b().by(rider),
    actor = () => member(rider).actor;
  const trace = (op, detail = {}) =>
    stamps.push({ op, n: b().round, t: clock(), ...structuredClone(detail) });
  const pair = watchmen(h, access, rider, trace);
  const idx = () => zones.indexOf(at(rider));
  const posts = watchExit(h, access, rider, trace, idx);
  let memoryEnd = -1,
    torchOut = false,
    litAt = null,
    escapedAt = null;
  const street = (p) => (p[1] >= 205 && p[0] >= 230) || idx() >= 51;
  const me = (o) => active && o.actorId === rider && turnId === rider && leaseFor(rider) && able(rider);
  const capacity = () => h.freeHand(rider) && h.load(rider) + 1 <= 15 * h.strength(rider);
  const carrying = () =>
    holder(flame) === rider && h.held.get(rider).includes(flame) && clock() < lightUntil;
  const lit = (p) =>
    street(p) ||
    (at(flame) === at(rider) &&
      !holder(flame) &&
      lightUntil &&
      clock() < lightUntil &&
      !torchOut &&
      !acid(unit().point) &&
      rule.distance(p, unit().point) <= 40 &&
      clear(unit().point, p)) ||
    (p[0] <= 175 && p[1] >= 80) ||
    (carrying() && rule.distance(unit().point, p) <= 40 && clear(unit().point, p));
  const ok = { ok: true, apply: true };
  const lamp = action(
    'dens-torch',
    '5etools-src/data/items.json#/item/2416',
    (o) => {
      if (
        !me(o) ||
        cfg.sight !== 'torch' ||
        torchOut ||
        at(rider) !== at(flame) ||
        holder(flame) ||
        !capacity() ||
        b().dark(unit().point)
      )
        return [];
      if (access.free(rider)) return [{ item: flame, channel: 'free' }];
      return channelFree(rider, 'main') ? [{ item: flame }] : [];
    },
    () => ({
      ...ok,
      effects: [{ kind: 'custody', entityId: flame, at: at(rider), fromHolder: null, toHolder: rider }],
    }),
    (ctx) => {
      h.held.get(rider).push(flame);
      h.refresh();
      litAt ??= clock();
      lightUntil = litAt + 3600;
      trace('torch', { key: ctx.actionId, lightUntil });
    },
  );
  const douse = action(
    'dens-douse',
    source,
    (o) => {
      if (!me(o) || !carrying() || !posts.hideNow() || !access.free(rider)) return [];
      // Remember only a short unobscured, actually lit stretch to B6.
      const point = unit().point;
      const observed = track.slice(idx() + 1, 52);
      return observed.every((p) => canSee(p) && clear(point, p) && rule.distance(point, p) <= 40)
        ? [{ channel: 'free', item: flame }]
        : [];
    },
    () => ok,
    (ctx) => {
      memoryEnd = 51;
      torchOut = true;
      lightUntil = null;
      h.held.set(
        rider,
        h.held.get(rider).filter((x) => x !== flame),
      );
      h.refresh();
      trace('douse', { key: ctx.actionId, index: idx(), memoryEnd });
    },
  );
  const incite = action(
    'dens-rage',
    'XPHB:5etools-src/data/class/class-barbarian.json#/classFeature/25',
    (o) => {
      if (
        !me(o) ||
        actor().p.cls !== 'Barbarian' ||
        !actor().bonus ||
        !channelFree(rider, 'bonus') ||
        actor().con
      )
        return [];
      return actor().rageOn || actor().rages ? [{ channel: 'bonus' }] : [];
    },
    () => ok,
    (ctx) => {
      const a = actor(),
        t = leaseFor(rider),
        u = unit(),
        before = a.rages;
      if (!a.rageOn) {
        assert.ok(a.rages > 0);
        a.rageOn = true;
        a.rages--;
        if (
          !pair.held() &&
          !unit().prone &&
          !b().attached(unit()).length &&
          indexable() &&
          canGo() &&
          !posts.hideNow()
        ) {
          const extra = Math.floor(a.p.speed / 2);
          t.movement += extra;
          pounce = { token: t.token, until: t.moved + extra };
        }
      }
      u.rageEnd = b().round + 1;
      trace('rage', {
        key: ctx.actionId,
        before,
        after: a.rages,
        budget: t.movement,
        until: u.rageEnd,
        pounce: pounce?.token === t.token,
      });
    },
  );
  const pull = action(
    'dens-release',
    source,
    (o) => (me(o) && pair.held() && channelFree(rider, 'main') ? [{}] : []),
    () => ok,
    () => pair.release(),
  );
  const avoid = action(
    'dens-disengage',
    source,
    (o) => (me(o) && channelFree(rider, 'main') ? [{}] : []),
    () => ok,
    (ctx) => {
      safe = leaseFor(rider).token;
      trace('disengage', { key: ctx.actionId });
    },
  );
  const lift = action(
    'dens-lift',
    source,
    (o) =>
      me(o) &&
      !holder(stone) &&
      at(stone) === at(rider) &&
      capacity() &&
      access.free(rider) &&
      !pair.held() &&
      !b().dark(unit().point) &&
      lit(unit().point)
        ? [{ channel: 'free', item: stone }]
        : [],
    () => ({
      ...ok,
      effects: [{ kind: 'custody', entityId: stone, at: at(rider), fromHolder: null, toHolder: rider }],
    }),
    (ctx) => {
      h.held.get(rider).push(stone);
      h.refresh();
      trace('retake', { key: ctx.actionId });
    },
  );
  const indexable = () => idx() >= 0 && idx() + 1 < zones.length;
  const price = (i, t) => {
    const cost = rule.cost(track[i], track[i + 1], t.diagonal ?? 0);
    return { ...cost, feet: cost.feet + 5 * Number(acid(track[i + 1])) };
  };
  function blocked(p) {
    if (pair.blocks(p)) return true;
    return b().units.some(
      (v) =>
        !v.escaped &&
        v.hp &&
        v !== unit() &&
        !v.on &&
        footprint(v.point, v === b().boss ? 3 : 1).some((x) => String(x) === String(p)),
    );
  }
  function canSee(p) {
    return (
      (lit(p) || (idx() >= 45 && idx() < memoryEnd && p === track[idx() + 1])) &&
      !b().dark(p) &&
      !b().dark(unit().point) &&
      b().breathing(unit())
    );
  }
  function canGo() {
    if (!indexable() || pair.held() || unit().prone || !unit().hp || holder(stone) !== rider)
      return false;
    const to = track[idx() + 1];
    return !blocked(to) && canSee(to);
  }
  function acidHit(cause, owner) {
    const v = unit();
    if (v.actor.dead || pair.held() || !acid(v.point)) return;
    const tag = b().round + '/acid/' + cause + '/' + owner;
    const ds = [rand(tag, 10), rand(tag, 10)];
    trace('acid', { cause, owner, ds, at: idx(), before: v.hp });
    b().harm(v, b().sum(ds), 'B9-acid');
  }
  const walk = action(
    'dens-walk',
    source,
    (o) => {
      if (!me(o) || !canGo()) return [];
      const t = leaseFor(rider);
      return t.moved + price(idx(), t).feet <= t.movement
        ? [{ channel: 'movement', to: zones[idx() + 1] }]
        : [];
    },
    (ctx) => {
      const i = idx();
      assert.deepEqual(unit().point, track[i]);
      return { ...ok, effects: [h.moveEffect([rider], zones[i], zones[i + 1])], payload: { i } };
    },
    (ctx, { payload: { i } }) => {
      const t = leaseFor(rider),
        cost = price(i, t),
        debt = t.diagonal ?? 0;
      t.moved += cost.feet;
      t.diagonal = cost.carry;
      unit().point = [...track[i + 1]];
      unit().sheltered = false;
      for (const v of b().attached(unit())) v.point = [...unit().point];
      trace('walk', {
        key: ctx.actionId,
        i: i + 1,
        debt,
        cost,
        paid: t.moved,
        budget: t.movement,
        vision: carrying() ? 'torch' : cfg.sight,
        safe: t.token === safe,
      });
    },
  );
  function exposure(next) {
    const t = leaseFor(rider);
    if (t.token === safe) return [];
    const foes = b().foes.filter(
      (v) =>
        !reactions.has(v.id) &&
        v.hp &&
        !v.on &&
        b().eyes(v, unit()) &&
        b().gap(v, unit().point) <= (v === b().boss ? 10 : 5) &&
        b().gap(v, next) > (v === b().boss ? 10 : 5),
    );
    return [...foes, ...pair.danger(unit().point).filter((v) => !near(rule, v.point, 2, next, 10))];
  }
  function intercept(next) {
    const list = exposure(next);
    if (!list.length) return;
    world(() => {
      for (const v of list.filter((x) => x.id !== undefined && !x.id.startsWith('den-'))) {
        if (!unit().hp) break;
        reactions.add(v.id);
        trace('reaction', { enemy: v.id, index: idx() });
        if (v === b().boss) b().swing(v, unit(), 'rend', 11, 2, 6, 6, { extra: true });
        else {
          const hit = b().swing(v, unit(), 'crush', 5, 1, 6, 3);
          if (hit.hit) {
            v.on = rider;
            v.point = [...unit().point];
            v.covers = hit.bias > 0;
            b().record('attach', v.id, rider, v.covers);
          }
        }
      }
      if (unit().hp) pair.opportunity(next);
    });
    flush();
  }
  function perception() {
    const room = b(),
      alert = idx();
    pair.enter(alert);
    posts.observe(alert, carrying());
    for (const v of room.foes) if (v.hp && room.eyes(v, unit())) memory.set(v.id, [...unit().point]);
  }
  function travel(s) {
    const room = b(),
      r = unit();
    if (!able(rider) || clock() < s.session.nextOwnTurnAt(rider)) return;
    acting(rider);
    posts.active(rider);
    turnId = rider;
    hazardUsed = null;
    let index = idx();
    s.sceneTurn(rider, (view) => {
      const t = leaseFor(rider);
      if (idx() !== index) {
        if (acid(r.point) && !acid(track[index]) && hazardUsed !== t.token) {
          hazardUsed = t.token;
          world(() => acidHit('enter', rider));
          flush();
        }
        index = idx();
        if (!r.hp) return null;
        perception();
      }
      if (!able(rider)) return null;
      if (pounce?.token === t.token) {
        if (
          t.moved < pounce.until &&
          indexable() &&
          canGo() &&
          t.moved + price(idx(), t).feet <= pounce.until
        ) {
          const first = find(view, walk.id);
          if (first && !exposure(track[idx() + 1]).length) return first;
        }
        t.movement -= Math.max(0, pounce.until - t.moved);
        pounce = null;
      }
      if (idx() === zones.length - 1) return null;
      const more = find(view, incite.id);
      if (more && (pair.held() || r.actor.rageOn)) return more;
      if (pair.held()) return find(view, pull.id);
      if (room.attached(r).length && !room.breathing(r)) return access.instruct(rider, view);
      if (r.prone) return find(view, 'perch-rise');
      if (holder(stone) !== rider) {
        const recover = find(view, lift.id);
        if (recover) return recover;
        if (!access.free(rider)) return null;
        halt = 'loose';
        return null;
      }
      if (cfg.sight === 'torch' && !carrying() && !torchOut && at(flame) === at(rider)) {
        const clearTool = find(
          view,
          'stow',
          (x) => x.item === rider + '-crowbar' && x.channel === 'free',
        );
        if (clearTool) return clearTool;
        const take = find(view, lamp.id);
        if (take) return take;
      }
      if (posts.hideNow()) {
        if (more) return more;
        const putAway = find(view, douse.id);
        if (putAway) return putAway;
        if (torchOut) {
          const hide = find(view, posts.hide.id);
          if (hide) return hide;
          if (!channelFree(rider, 'main')) return null;
        }
      }
      const next = track[idx() + 1];
      if (!canSee(next)) {
        trace('unlit', { index: idx(), magical: room.dark(next) || room.dark(r.point) });
        if (
          !room.dark(next) &&
          !room.dark(r.point) &&
          !room.attached(r).length &&
          (!carrying() || cfg.sight === 'none')
        )
          halt = 'dark';
        return null;
      }
      if (blocked(next)) {
        trace('blocked', { index: idx() });
        return null;
      }
      const threats = exposure(next);
      if (threats.length && cfg.pace === 'safe' && channelFree(rider, 'main'))
        return find(view, avoid.id);
      if (more) return more;
      const go = find(view, walk.id);
      if (go) {
        if (threats.length) intercept(next);
        if (!r.hp || !canGo()) return null;
        return go;
      }
      if (t.moved + price(idx(), t).feet > t.movement) return find(view, 'dash');
      return null;
    });
    // An entry may end the turn by knocking its mover down. Conditions
    // above were resolved before offering any further movement.
    posts.active(null);
    acting(null);
    turnId = null;
  }
  function pursuit(room) {
    room.outside({
      sees: (u, v) => {
        if (u.station) return v === unit() && posts.visible(u, idx());
        if (v.station) return u === unit() && posts.visible(v, idx());
        if (
          !u.pc &&
          v === unit() &&
          (cfg.pursuit === 'separate' || (cfg.pursuit === 'hold' && idx() > mouth + 2))
        )
          return false;
        if (!u.pc && v.pc) {
          const reach = u === room.boss ? 120 : 60;
          return (
            near(rule, u.point, u === room.boss ? 3 : 1, v.point, reach) &&
            (room.distance(u, v) <= 60 || !room.dark(v.point))
          );
        }
        if (u === unit() && !v.pc && !canSee(v.point)) return false;
        return clear(u.point, v.point);
      },
      fly: (u, goal, feet, reach) => {
        const visible = room.alive().filter((v) => room.eyes(u, v));
        if (visible.length) memory.set(u.id, [...goal.point]);
        const target = memory.get(u.id);
        if (!target || (cfg.pursuit === 'hold' && !visible.length)) return;
        pursue(room, u, target, feet, reach);
      },
      clips: (origin, pt) => !clear(origin, pt),
    });
  }
  function run(s, old, pilotTurn, conclude) {
    const room = b(),
      logAt = s.session.audit().length,
      tapeAt = room.reveal().tape.length;
    const before = old.after,
      init = defender.release().order;
    assert.equal(before.stage, 'foot-stop');
    assert.equal(before.end.at, clock());
    const returning = returnPost(rule, old, clock());
    assert.ok(old.first.prior.log.west);
    active = true;
    lane(rule);
    pursuit(room);
    perception();
    let last = init.findIndex((v) => v.role === 'second');
    const map = {
      ...posts.groups(),
      pilot: [room.by(B)],
      second: [unit()],
      Sablewing: [room.boss],
      Darkmantles: room.foes.slice(1, 4),
      Dens: pair.units,
    };
    const begin = room.round;
    const stop = (reason) => {
      const tx = s.session.audit().slice(logAt);
      assert.deepEqual(s.session.assessment().executionFaults, []);
      const state = room.reveal();
      return {
        reason,
        returning,
        escapedAt,
        posts: posts.report(),
        start: before.end.at,
        at: clock(),
        rankEligible: false,
        begin,
        endRound: room.round,
        index: escapedAt === null ? idx() : zones.length - 1,
        record: stamps,
        watch: pair.report(),
        end: state.final,
        tape: state.tape.slice(tapeAt),
        party: ['wizard', 'cleric', B, 'rogue'].map((id) => {
          const a = member(id).actor;
          return [
            id,
            at(id),
            a.hp,
            !!a.dead,
            !!a.stable,
            a.failures,
            a.successes,
            [...a.slots],
            a.rages,
          ];
        }),
        cargo: ['B6-gem', stone, flame].map((k) => [k, at(k), holder(k)]),
        ops: tx
          .filter((t) => t.type === 'completion' || (t.type === 'world' && t.adapterId === 'perch-fall'))
          .map((t) => [
            t.actorId,
            t.actionId,
            t.adapterId,
            t.channel ?? null,
            t.startedAt,
            t.at,
            t.declaration?.to ?? null,
            t.changes
              .filter((e) => [rider, B, stone, 'B6-gem', flame].includes(e.id))
              .map((e) => [e.id, e.from, e.at, e.oldHolder, e.holder]),
          ]),
        debits: tx
          .filter((e) => e.type === 'payment')
          .map((e) => [
            e.actorId,
            e.actionId,
            e.at,
            e.accepted,
            e.before[e.actorId].state.slots,
            e.after[e.actorId].state.slots,
          ]),
        spells: s.league
          .report()
          .shields.slice(old.first.after.record.shields.length + before.shields.length),
      };
    };
    for (let count = 0; count <= 48; count++) {
      if (count) {
        s.session.advanceTo(clock() + 6);
        world(() => room.next(begin + count));
        last = -1;
      }
      if (clock() >= h.nightAt) return stop('night');
      let order = [...init, ...posts.orders()];
      if (pair.joined()) order.push({ role: fungus, total: pair.joined().total, index: 6 });
      const sort = () => order.sort((x, y) => y.total - x.total || x.index - y.index);
      sort();
      for (let j = last + 1; j < order.length; j++) {
        const row = order[j];
        for (const u of map[row.role] ?? []) {
          if (u.escaped || (u.pc && u.actor.dead) || (!u.pc && !u.hp)) continue;
          if (u === unit() && u.actor.stable && !acid(u.point) && room.breathing(u)) continue;
          trace('turn', { who: u.id, place: idx(), hp: u.hp });
          world(() => {
            room.start(u);
            if (u === unit()) acidHit('start', u.id);
            reactions.delete(u.id);
          });
          flush();
          if (u === unit()) {
            if (u.hp) travel(s);
            for (const added of posts.orders())
              if (!order.some((v) => v.role === added.role)) {
                order.push(added);
                sort();
                j = order.indexOf(row);
              }
            if (pair.joined() && !order.some((v) => v.role === fungus)) {
              order.push({ role: fungus, total: pair.joined().total, index: 6 });
              sort();
              j = order.indexOf(row);
            }
          } else if (row.role === 'pilot') {
            if (u.hp) pilotTurn(s, u);
          } else if (u.station) world(() => posts.act(u));
          else if (row.role === fungus) world(() => pair.act(u));
          else world(() => room.enemy(u));
          flush();
          if (u === unit() && idx() === zones.length - 1 && u.hp && !room.attached(u).length) {
            world(() => room.leave([rider]));
            escapedAt = clock();
            trace('coast', { index: idx() });
          }
          world(() => {
            room.end(u);
            pair.finish();
          });
          flush();
          if (escapedAt !== null) {
            const other = room.by(B);
            if (other.escaped || other.actor.dead || (other.actor.stable && room.breathing(other))) {
              if (holder(stone) === rider && conclude(s)) return stop('installed');
              return stop('coast');
            }
          }
          if (halt) return stop(halt);
          if (
            unit().actor.dead ||
            (unit().actor.stable && !acid(unit().point) && room.breathing(unit()))
          ) {
            const other = room.by(B);
            if (other.escaped || other.actor.dead || (other.actor.stable && room.breathing(other)))
              return stop(unit().actor.dead ? 'dead' : 'stable');
          }
        }
      }
    }
    return stop('limit');
  }
  return {
    run,
    active: () => active,
    adapters: [posts.hide, douse, lamp, incite, pull, avoid, lift, walk],
  };
}
