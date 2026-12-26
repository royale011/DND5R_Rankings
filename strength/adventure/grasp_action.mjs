// Optional ruling, never a free pickup. The floor is still a separate state.
import assert from 'node:assert/strict';
import { stone, B, store } from './vigil_knowledge.mjs';
import { footprint } from './contest_space.mjs';
import { stream } from './contest_rounds.mjs';
import { faces } from './reach_contact.mjs';

const rageSource = 'XPHB:5etools-src/data/class/class-barbarian.json#/classFeature/25',
  songSource = 'XPHB:5etools-src/data/class/class-bard.json#/classFeature/28',
  trial = 'project:2D-held-sapphire';
export function waitFace(seed, role, cls) {
  const base = faces(seed, role);
  return cls === 'Barbarian' ? Math.max(base, faces(seed, role + '/advantage')) : base;
}
export function resolveCheck(roll, mod, advantage, disadvantage, gift) {
  const bias = Number(advantage) - Number(disadvantage);
  const first = roll('check', 20),
    second = bias ? roll('check', 20) : null;
  const face = bias ? (bias > 0 ? Math.max(first, second) : Math.min(first, second)) : first;
  const dc = 8 + 6 + 5;
  const die = gift && face + mod < dc ? roll('inspire', 10) : null;
  return { first, second, face, bias, mod, die, dc, passed: face + mod + (die ?? 0) >= dc };
}
// The low claw is the footprint cell closest to the place of the pickup.
// Bind the point before looking at the passenger. A raised claw is unreachable.
export function grip(b, origin) {
  return footprint(b.boss).sort(
    (a, c) =>
      b.rule.distance(a, origin) - b.rule.distance(c, origin) ||
      a.reduce((s, v, i) => s + (v - origin[i]) ** 2, 0) -
        c.reduce((s, v, i) => s + (v - origin[i]) ** 2, 0) ||
      a[0] - c[0] ||
      a[1] - c[1],
  )[0];
}
export function attempt(h, access, mate, defender, events, active, trip) {
  const { at, clock, member, leaseFor, able, channelFree, holder, rule, action, held } = h;
  const combat = access.current;
  const roll = stream(h.seed);
  const opt = h.situation.grasp;
  const actor = (id) => member(id).actor;
  let taken = null,
    used = null,
    given = null,
    advanced = false;
  const visible = (id) => {
    const b = combat(),
      u = b.by(id);
    if (
      !u?.hp ||
      u.escaped ||
      !b.boss.hp ||
      !b.boss.guarding ||
      holder(stone) !== store(at(stone)) ||
      at(id) !== at(stone)
    )
      return false;
    return b.eyes(u, b.boss) && b.eyes(u, { point: grip(b, defender.truth()) });
  };
  function opportunity() {
    if (
      !trip() ||
      used ||
      opt.rule === 'closed' ||
      !able(mate) ||
      !able(B) ||
      !visible(mate) ||
      !h.freeHand(mate) ||
      !h.day.canLoad(mate, stone)
    )
      return null;
    const b = combat(),
      u = b.by(mate),
      pilot = b.by(B);
    if (b.attached(u).length || u.prone || !b.eyes(u, pilot) || b.distance(u, pilot) > 5) return null;
    const point = grip(b, defender.truth());
    if (rule.distance(u.point, point) <= 5) return { point, steps: [] };
    // At the pile there is one short path around the companion. Do not
    // walk through a creature, into a wall, or out of an enemy's reach.
    if (advanced || u.point.join() != '155,110,0') return null;
    const steps = [
      [155, 105, 0],
      [150, 105, 0],
    ];
    if (rule.distance(steps.at(-1), point) > 5) return null;
    let p = u.point;
    for (const cell of steps) {
      if (
        !b.geometry.valid(
          u,
          cell,
          b.units.filter((x) => !x.escaped),
        ) ||
        rule.distance(cell, pilot.point) > 5
      )
        return null;
      for (const enemy of b.foes.filter((x) => x.hp && !x.on)) {
        const reach = enemy === b.boss ? 10 : 5;
        if (b.gap(enemy, p) <= reach && b.gap(enemy, cell) > reach) return null;
      }
      if (b.dark(cell)) return null;
      p = cell;
    }
    return { point, steps };
  }
  const can = (o, id, ch) => o.actorId === id && active() === id && able(id) && channelFree(id, ch);
  const inspire = action(
    'grasp-inspire',
    songSource,
    (o) => {
      if (!can(o, B, 'bonus') || !opt.song || given || !trip() || !visible(B) || !opportunity())
        return [];
      const bard = actor(B),
        m = member(B);
      if (
        !bard.bonus ||
        bard.inspire < 1 ||
        bard.p.inspire !== 10 ||
        !m.sourceInventory.some(
          (x) => x.resource === 'Bardic Inspiration' && x.sourceRef.sourceId === songSource,
        )
      )
        return [];
      const b = combat();
      if (!b.breathing(b.by(B)) || b.distance(b.by(B), b.by(mate)) > 60 || !b.eyes(b.by(mate), b.by(B)))
        return [];
      return [{ channel: 'bonus', target: mate }];
    },
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const bard = actor(B);
      assert.ok(!given && bard.inspire > 0 && !bard.bonus);
      given = {
        op: 'inspire',
        who: B,
        to: mate,
        at: clock(),
        id: ctx.actionId,
        before: bard.inspire,
        after: --bard.inspire,
      };
      events.push(given);
    },
  );
  const rage = action(
    'grasp-rage',
    rageSource,
    (o) => {
      if (!can(o, mate, 'bonus') || !opt.rage || !opportunity()) return [];
      const a = actor(mate);
      return a.p.cls === 'Barbarian' &&
        a.p.level === 10 &&
        a.rages > 0 &&
        a.bonus &&
        !a.rageOn &&
        !a.con &&
        a.p.speed === 40
        ? [{ channel: 'bonus' }]
        : [];
    },
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const a = actor(mate);
      assert.ok(!a.bonus && a.rages > 0 && !a.rageOn);
      a.rageOn = true;
      combat().by(mate).rageEnd = combat().round + 1;
      events.push({
        op: 'rage',
        id: ctx.actionId,
        who: mate,
        at: clock(),
        before: a.rages,
        after: --a.rages,
      });
    },
  );
  function moveAllowed(o) {
    if (active() !== mate || o.actorId !== mate || !channelFree(mate, 'main')) return [];
    const p = opportunity(),
      t = leaseFor(mate);
    if (!p?.steps.length || !t || t.moved + 10 > t.movement) return [];
    return [{ channel: 'movement', steps: p.steps }];
  }
  const close = action(
    'grasp-close',
    trial,
    moveAllowed,
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const b = combat(),
        u = b.by(mate),
        t = leaseFor(mate),
        steps = ctx.attempt.steps;
      const path = [u.point, ...steps],
        cost = rule.walk(path, { carry: t.diagonal ?? 0 });
      assert.ok(!advanced && cost.feet === 10 && t.moved + cost.feet <= t.movement);
      t.moved += cost.feet;
      t.diagonal = cost.carry;
      u.point = [...steps.at(-1)];
      advanced = true;
      b.record('grasp-step', mate, path);
      events.push({
        op: 'close',
        who: mate,
        id: ctx.actionId,
        at: clock(),
        path,
        spent: t.moved,
        budget: t.movement,
      });
    },
  );
  const wrench = action(
    'grasp-check',
    trial,
    (o) => {
      if (!can(o, mate, 'main')) return [];
      const goal = opportunity();
      return goal && !goal.steps.length ? [{ item: stone }] : [];
    },
    (ctx) => {
      const b = combat(),
        a = actor(mate),
        u = b.by(mate),
        p = opportunity();
      assert.ok(!used && p && !p.steps.length && b.breathing(u));
      const rollKey = 'grasp/' + b.round + '/passenger/B13-gem/1/';
      const die = (name, faces) => roll(rollKey + name, faces);
      const adv = !!a.rageOn;
      const result = resolveCheck(
        die,
        a.p.mod.Athletics - b.tired(u),
        adv,
        opt.rule === 'hard',
        !!given && clock() < given.at + 3600,
      );
      return {
        ok: true,
        apply: true,
        payload: {
          op: 'check',
          at: clock(),
          turn: b.round,
          id: ctx.actionId,
          who: mate,
          cls: a.p.cls,
          position: u.point,
          dragon: b.boss.point,
          point: p.point,
          rollKey,
          adv,
          ...result,
        },
        effects: result.passed
          ? [
              {
                kind: 'custody',
                entityId: stone,
                fromHolder: holder(stone),
                toHolder: mate,
                at: at(stone),
              },
            ]
          : [],
      };
    },
    (ctx, { payload: v }) => {
      assert.ok(!used);
      used = v;
      events.push(v);
      if (v.passed) {
        taken = v;
        held.get(mate).push(stone);
        h.refresh();
        combat().boss.guarding = false;
      }
    },
  );
  return {
    adapters: [inspire, rage, close, wrench],
    decide: (view, id) => {
      const get = (op) => view.attempts.find((d) => d.adapterId === op.id);
      if (id === B) return get(inspire);
      if (id !== mate) return;
      return get(rage) ?? get(close) ?? get(wrench);
    },
    floor: () => taken?.position ?? defender.truth(),
  };
}
