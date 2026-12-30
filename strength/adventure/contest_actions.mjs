// Bounded choices. These never inspect a future roll, the day score, enemy
// HP, spell resistance uses or recharge rolls. Heroes keep their last DD.
import assert from 'node:assert/strict';
import { footprint } from './contest_space.mjs';

export const dd = 'Dimension Door';
const image = 'Polymorph',
  bolt = 'Magic Missile',
  blast = 'Fireball',
  staticSpell = 'Synaptic Static';
const word = 'Healing Word',
  mock = 'Vicious Mockery';
const pool = new Set([bolt, blast, staticSpell, image, word, mock]);

export function keepsReturn(slots, rank) {
  if (rank < 4) return true;
  return slots.slice(3).reduce((a, b) => a + b, 0) > 1;
}
export function payments(m) {
  const rows = [];
  for (const g of m.sourceInventory) {
    const name = g.resource;
    if (!pool.has(name) || !g.families?.length) continue;
    const route = name === mock ? 'cantrip' : 'slot';
    if (!g.families.includes(route)) continue;
    if (route === 'cantrip' ? !m.access().classCantrips?.includes(name) : !m.actor.prepared.has(name))
      continue;
    const claim = { spell: name, grantId: g.grantId, route };
    const before = m.io.snapshot();
    for (const { cost: q } of m.io.enumerate({ actorId: m.id, claim }, before)) {
      if (q.duration !== 6 || !keepsReturn(m.actor.slots, q.rank)) continue;
      if (q.channel !== (name === word ? 'bonus' : 'main')) continue;
      rows.push({ channel: q.channel, claim: { ...claim, rank: q.rank } });
    }
  }
  return rows;
}

export function choose(b, u, m, { form, bruised }, main, bonus) {
  const { by, sortBy, foes, heroes, present, live, distance, geometry, eyes } = b;
  const allies = present();
  const standing = live(foes);
  const friends = allies.filter((v) => !v.actor.dead && (u === v || eyes(u, v)));
  const prepare = () => payments(m);
  const affixed = b.attached(u);
  if (main && affixed.length && !b.breathing(u))
    return { name: 'detach', target: affixed.find((t) => t.covers).id, channel: 'main' };
  const pay = u.form || !b.breathing(u) ? [] : prepare();
  const pick = (name, low = false) =>
    pay
      .filter((e) => e.claim.spell === name)
      .sort((a, c) => (low ? 1 : -1) * (a.claim.rank - c.claim.rank))[0];
  const action = (name, t, price, extra = {}) => ({
    name,
    target: t.id,
    channel: 'main',
    ...price,
    ...extra,
  });
  const recover = pick(word, true);
  if (bonus && recover) {
    const lost = sortBy(
      friends.filter((v) => v.hp === 0 && distance(u, v) <= 60),
      (v) => (v.id === 'wizard' ? 0 : 1),
    )[0];
    if (lost) return action(word, lost, recover);
  }
  if (!main || !standing.length) return null;
  const outside = standing.filter((v) => !geometry.screens(u, v));
  // Only a located enemy may be attacked without sight. In this encounter
  // the creatures have made noise/attacked, not successfully used Hide.
  const seen = outside.filter((v) => eyes(u, v));
  const saw = sortBy(seen, (v) => (v === b.boss ? 0 : 1));
  const nearest = sortBy(outside, (v) => distance(u, v));
  if (u.form) {
    const v = nearest.find((x) => distance(u, x) <= 10);
    if (v) return action('ape', v);
    return action('dodge', u);
  }
  if (bruised && bonus && recover) {
    const ally = sortBy(
      friends.filter((t) => t.hp > 0 && t.hp < t.max / 2 && distance(u, t) <= 60),
      (v) => v.hp / v.max,
    )[0];
    if (ally) return action(word, ally, recover);
  }
  const guard = by('cleric');
  const morph = pick(image, true);
  if (
    form &&
    morph &&
    !u.actor.con &&
    guard?.hp &&
    !guard.form &&
    !guard.escaped &&
    friends.includes(guard) &&
    !b.attached(guard).length &&
    distance(u, guard) <= 60
  ) {
    const big = { id: guard.id, form: 'ape', point: guard.point };
    if (
      geometry.valid(
        big,
        big.point,
        b.units.filter((x) => x !== guard && !x.escaped),
      )
    )
      return action(image, guard, morph);
  }
  // Place the area on the known far side of a visible body. Never use a
  // hidden body's position to optimize the target point or intentionally
  // put a party member inside an area. Resolve actual victims separately.
  for (const [name, range] of [
    [blast, 150],
    [staticSpell, 120],
  ]) {
    const receipt = pick(name);
    if (!receipt) continue;
    const choices = [];
    for (const v of saw) {
      for (const p of footprint(v)) {
        for (const axis of [
          [0, 0, 0],
          [-1, 0, 0],
          [1, 0, 0],
          [0, 1, 0],
          [0, -1, 0],
          [0, 0, 1],
        ]) {
          const center = p.map((x, i) => x + axis[i] * 20);
          if (
            center[2] > 80 ||
            center[0] < 75 ||
            center[0] > 175 ||
            center[1] < 35 ||
            center[1] > 135 ||
            geometry.gap(u, center) > range
          )
            continue;
          if (allies.some((x) => geometry.gap(x, center) <= 20)) continue;
          const n = saw.filter((x) => geometry.gap(x, center) <= 20).length;
          choices.push({ center, n, v });
        }
      }
    }
    const area = choices.sort((x, y) => y.n - x.n)[0];
    if (area && (area.n >= 2 || name === staticSpell || !pick(bolt)))
      return action(name, area.v, receipt, { center: area.center });
  }
  const missile = pick(bolt);
  if (missile && saw.length && distance(u, saw[0]) <= 120) return action(bolt, saw[0], missile);
  const jest = pick(mock);
  if (jest && nearest.some((v) => distance(u, v) <= 60)) return action(mock, nearest[0], jest);
  const target = nearest.find((v) => distance(u, v) <= 80);
  if (target) return action('basic', target);
  return action('dodge', u);
}

export function apply(b, u, act) {
  const { record, dice, sum, save, harm, swing, live, foes, by, distance, geometry, eyes } = b;
  const v = by(act.target),
    name = act.name,
    rank = act.claim?.rank;
  record('action', u.id, name, act.target, rank ?? null);
  if (act.claim) u.revealed = true;
  if (name === 'detach') {
    assert.ok(v.on === u.id);
    const face = b.roll(u.id + '/detach', 20);
    const mod = (u.form ? 6 : u.actor.p.mod.Athletics) - b.tired(u);
    if (face + mod >= 13) {
      v.on = null;
      v.covers = false;
      u.air = 0;
      // The released Small creature is immediately above the last host.
      let z = u.point[2] + 5;
      while (
        live(b.units).some(
          (w) => w !== v && w.point[2] === z && w.point[0] === u.point[0] && w.point[1] === u.point[1],
        )
      )
        z += 5;
      v.point = [u.point[0], u.point[1], z];
    }
    record('detach', u.id, v.id, face, mod, !v.on);
    return;
  }
  if (name === 'dodge') {
    u.dodge = true;
    return;
  }
  if (name === 'basic' || name === 'ape') {
    const ape = name === 'ape';
    const mod = u.role === 'guard' ? u.actor.p.stat[0] : u.actor.p.stat[1];
    const count = ape ? 2 : u.actor.p.atts;
    for (let i = 0; i < count; i++) {
      const t = [v, ...live(foes)].find(
        (x) => x.hp && !geometry.screens(u, x) && distance(u, x) <= (ape ? 10 : 80),
      );
      if (!t) break;
      if (ape) swing(u, t, name, 9, 3, 10, 6);
      else
        swing(u, t, name, u.actor.p.pb + mod, 1, u.role === 'guard' ? 8 : 6, mod, {
          ranged: distance(u, t) > 5,
        });
    }
    return;
  }
  assert.ok(act.claim?.spell === name);
  if (name === word) {
    assert.ok((u === v || eyes(u, v)) && !v.actor.dead && distance(u, v) <= 60);
    const ds = dice(name, 2 * rank, 4);
    const hp = v.hp;
    b.heal(v.actor, sum(ds) + u.actor.p.prime);
    record('heal', v.id, ds, hp, v.hp);
  } else if (name === image) {
    assert.ok(v.role === 'guard' && v.hp && eyes(u, v) && distance(u, v) <= 60 && u.actor.con === image);
    // A willing ally elects to fail the save. Original HP is retained.
    v.actor.temp = 168;
    v.source = u.id;
    v.form = 'ape';
    record('shape', v.id, v.hp, v.actor.temp);
  } else if (name === bolt) {
    assert.ok(eyes(u, v) && distance(u, v) <= 120);
    const ds = dice(name, rank + 2, 4);
    record('dice', name, ds, ds.length);
    harm(v, sum(ds) + ds.length, name);
  } else if (name === mock) {
    assert.ok(distance(u, v) <= 60);
    if (!save(v, 4, u.actor.p.dc, name)) {
      const ds = dice(name, 2, 6);
      record('dice', name, ds, 0);
      harm(v, sum(ds), name);
      v.mock = true;
    }
  } else {
    assert.ok(
      [blast, staticSpell].includes(name) && geometry.gap(u, act.center) <= (name === blast ? 150 : 120),
    );
    const targets = live(b.units).filter((t) => geometry.gap(t, act.center) <= 20);
    assert.ok(targets.length && targets.every((t) => !t.pc));
    const ds = dice(name, name === blast ? rank + 5 : 8, 6);
    record(
      'burst',
      name,
      act.center,
      targets.map((t) => t.id),
      ds,
    );
    for (const t of targets) {
      const half = save(t, name === blast ? 1 : 3, u.actor.p.dc, name);
      harm(t, Math.floor(sum(ds) / (half ? 2 : 1)), name);
      if (name === staticSpell && !half && t.hp) t.static = b.round + 10;
    }
  }
}

export function retreat(plan, team, hasGem) {
  if (plan === 'clear') return false;
  if (plan === 'escape') return true;
  assert.equal(plan, 'recover');
  return (
    hasGem || team.some((x) => x.hp === 0) || team.some((x) => x.actor.slots.length && x.hp * 2 <= x.max)
  );
}
