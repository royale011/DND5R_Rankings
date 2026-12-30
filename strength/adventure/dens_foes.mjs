// Trial-specific map. In particular a ray cannot cut diagonally through
// solid rock, and the three-square flier is wider than most of the tunnel.
import assert from 'node:assert/strict';
import {
  acid,
  clear,
  footprint,
  near,
  solid,
  track,
  mouth,
  watch,
  data,
  toFeet,
} from './dens_board.mjs';
import { stream } from './contest_rounds.mjs';
export function chase(rule, from, size, to, reach, budget, blocking, kind = 'walk') {
  const cost = (p) => Math.min(...footprint(p, size).map((q) => rule.distance(q, to)));
  const legal = (p) =>
    footprint(p, size).every(
      (q) => !solid(q) && !blocking.has(String(q)) && (kind !== 'plant' || !acid(q)),
    );
  const stop = (p) => near(rule, p, size, to, reach);
  // One action at a time. No route behind an unobserved target.
  const q = [{ p: from, path: [from], feet: 0, carry: 0, value: cost(from) }],
    seen = new Set();
  let best = q[0];
  while (q.length) {
    q.sort((a, b) => a.value - b.value || a.feet - b.feet);
    const u = q.shift(),
      key = [...u.p, u.carry].join('/');
    if (seen.has(key)) continue;
    seen.add(key);
    if (stop(u.p)) {
      best = u;
      break;
    }
    if (cost(u.p) < cost(best.p)) best = u;
    if (u.feet >= budget || u.value > budget + 30 || seen.size > 900) continue;
    for (let i = 0; i < 27; i++) {
      if (i === 13 || (kind !== 'fly' && Math.floor(i / 9) !== 1)) continue;
      const p = u.p.map((x, j) => x + 5 * ((Math.floor(i / 3 ** j) % 3) - 1));
      if (!legal(p) || seen.has([...p, u.carry].join('/'))) continue;
      const step = rule.walk([u.p, p], { carry: u.carry, blocked: (v) => !legal(v) });
      if (!step || step.feet + u.feet > budget) continue;
      const feet = u.feet + step.feet;
      q.push({
        p,
        path: [...u.path, p],
        feet,
        carry: step.carry,
        value: feet + Math.max(0, cost(p) - reach),
      });
    }
  }
  return {
    cells: best.path,
    feet: best.feet,
    budget,
    carry: best.carry,
    explored: seen.size,
    cut: seen.size > 900,
  };
}
export function pursue(b, u, target, budget, reach) {
  const size = u === b.boss ? 3 : 1;
  const blocked = new Set(
    b.units
      .filter((v) => v !== u && !v.escaped && v.hp && !v.on)
      .flatMap((v) => footprint(v.point, v === b.boss ? 3 : 1))
      .map(String),
  );
  const result = chase(b.rule, u.point, size, target, reach, budget, blocked, 'fly');
  u.point = [...result.cells.at(-1)];
  b.record('dens-flight', u.id, result, [...target]);
}
export function watchmen(h, access, rider, log) {
  const rule = h.rule,
    b = access.current;
  const random = stream(h.seed);
  const cfg = h.situation.dens;
  const units = data.sentries.map((pt, i) => ({
    id: 'den-' + i,
    point: toFeet(pt),
    hp: 123,
    charged: true,
    on: null,
    seen: null,
    reaction: true,
    starts: 0,
  }));
  let activation = null,
    captive = null,
    poison = new Set();
  const u = () => b().by(rider);
  const sees = (v, p) => near(rule, v.point, 2, p, 60);
  const touching = (v, p, d) => near(rule, v.point, 2, p, d);
  const danger = (p) => units.filter((v) => activation && touching(v, p, 10) && v.reaction);
  const tag = (v, op) => 'dens/' + b().round + '/' + v.id + '/' + op + '/carrier';
  const die = (v, op, n = 20) => random(tag(v, op), n);
  const say = (v, op, detail = {}) =>
    log(op, { id: v.id, base: [...v.point], runner: [...u().point], ...detail });
  function saving(v, op, index, disadv = false) {
    const a = u(),
      adv = index === 0 && a.actor.rageOn;
    const bias = Number(!!adv) - Number(!!disadv);
    const rolls = Array.from({ length: bias ? 2 : 1 }, () => die(v, op + '/save'));
    const bonus = a.save[index] - b().tired(a);
    const value = (bias > 0 ? Math.max(...rolls) : Math.min(...rolls)) + bonus;
    return { rolls, bias, bonus, pass: value >= 15 };
  }
  function enter(index) {
    if (!u().hp || u().escaped || cfg.fungi === 'off') return;
    for (const v of units) if (sees(v, u().point)) v.seen = [...u().point];
    if (activation || index < watch || !units.some((v) => sees(v, u().point))) return;
    const face = random('dens/join', 20);
    activation = { n: b().round, at: h.clock(), index, face, total: face + 4 };
    log('join', { ...activation, spotters: units.filter((v) => sees(v, u().point)).map((v) => v.id) });
  }
  function slam(v, op) {
    const t = u(),
      melee = touching(v, t.point, 10);
    assert.ok(t.hp && melee && sees(v, t.point));
    const cannotSee = !b().eyes(t, { point: nearest(v, t.point), pc: false });
    const bias =
      Number(!!captive || cannotSee || (!!t.prone && touching(v, t.point, 5))) -
      Number((!!t.dodge && !cannotSee) || (!!t.prone && !touching(v, t.point, 5)));
    const rolls = Array.from({ length: bias ? 2 : 1 }, () => die(v, op + '/hit'));
    const high = bias > 0 ? Math.max(...rolls) : Math.min(...rolls);
    const crit = high === 20,
      hit = crit || (high !== 1 && high + 7 >= t.ac);
    const mult = crit ? 2 : 1;
    const club = hit ? Array.from({ length: mult }, () => die(v, op + '/blunt', 10)) : [];
    const decay = hit ? Array.from({ length: mult * 2 }, () => die(v, op + '/rot', 6)) : [];
    const damage = hit ? Math.floor((b().sum(club) + 4) / (t.actor.rageOn ? 2 : 1)) + b().sum(decay) : 0;
    say(v, 'slam', {
      channel: op,
      rolls,
      bias,
      ac: t.ac,
      hit,
      crit,
      club,
      decay,
      rage: !!t.actor.rageOn,
      damage,
    });
    if (hit) b().harm(t, damage, 'rot');
  }
  function nearest(v, p) {
    return footprint(v.point, 2)
      .filter((q) => clear(q, p))
      .sort((x, y) => rule.distance(x, p) - rule.distance(y, p))[0];
  }
  function opportunity(next) {
    for (const v of danger(u().point)) {
      if (!u().hp || touching(v, next, 10)) continue;
      v.reaction = false;
      slam(v, 'opportunity');
    }
  }
  function act(v) {
    const t = u();
    v.starts++;
    v.reaction = true;
    poison.delete(v.id);
    for (const x of b().foes) if (x.densToxin === v.id) x.densToxin = null;
    t.densPoison = poison.size > 0;
    const recharge = v.charged ? null : die(v, 'recharge', 6);
    if (recharge >= 5) v.charged = true;
    say(v, 'start', { recharge, charged: v.charged });
    if (!t.hp || t.escaped) return;
    if (sees(v, t.point)) v.seen = [...t.point];
    if (!v.seen) return;
    // Prefer the ranged effect at a distance. If a body is already
    // in reach, try to graft it before a save, not after.
    const ranged = cfg.fungi === 'spores' && v.charged && sees(v, t.point);
    if (!ranged && !v.on && !touching(v, t.point, 5)) {
      const blocked = new Set(
        units
          .filter((w) => w !== v)
          .flatMap((w) => footprint(w.point, 2))
          .map(String),
      );
      for (const enemy of b().foes.filter((x) => x.hp))
        for (const pt of footprint(enemy.point, enemy === b().boss ? 3 : 1)) blocked.add(String(pt));
      blocked.add(String(t.point));
      if (captive) blocked.add(String(captive.from));
      const trail = chase(rule, v.point, 2, v.seen, 5, 40, blocked, 'plant');
      say(v, 'advance', { trail, goal: v.seen });
      v.point = trail.cells.at(-1);
    }
    if (!sees(v, t.point)) return;
    if (!captive && touching(v, t.point, 5)) {
      const roll = saving(v, 'graft', 0);
      const p = nearest(v, t.point);
      say(v, 'absorb', { ...roll, to: p });
      if (!roll.pass) {
        captive = {
          from: [...t.point],
          index: track.findIndex((k) => String(k) === String(t.point)),
          v,
        };
        v.on = t.id;
        t.point = [...p];
      }
    }
    if ((!touching(v, t.point, 10) && v.charged) || ranged) {
      assert.ok(v.charged && sees(v, t.point));
      const roll = saving(v, 'spore', 2, !!captive);
      const ds = Array.from({ length: 8 }, () => die(v, 'spore/harm', 6));
      const amount = Math.floor(b().sum(ds) / (roll.pass ? 2 : 1));
      const caught = b().units.filter(
        (w) => w !== t && !w.escaped && w.hp && near(rule, w.point, w === b().boss ? 3 : 1, t.point, 20),
      );
      const bystanders = units
        .filter((other) => near(rule, other.point, 2, t.point, 20))
        .map((other) => other.id);
      say(v, 'bomb', {
        ...roll,
        ds,
        damage: amount,
        immune: bystanders,
        center: t.point,
        others: caught.map((w) => w.id),
      });
      v.charged = false;
      if (!roll.pass) {
        poison.add(v.id);
        t.densPoison = true;
      }
      b().harm(t, amount, 'spores');
      for (const target of caught) {
        const save = b().save(target, 2, 15, 'spores/' + v.id);
        b().harm(target, Math.floor(b().sum(ds) / (save ? 2 : 1)), 'spores');
        if (!save) target.densToxin = v.id;
      }
    } else for (let j = 0; j < 2 && t.hp && touching(v, t.point, 10); j++) slam(v, 'slam-' + j);
  }
  function release() {
    const { from, v } = captive,
      t = u();
    const bias = Number(!!t.actor.rageOn) - Number(!!t.densPoison);
    const rolls = Array.from({ length: bias ? 2 : 1 }, () => die(v, 'escape'));
    const bonus = t.actor.p.mod.Athletics - b().tired(t);
    const pass = (bias > 0 ? Math.max(...rolls) : Math.min(...rolls)) + bonus >= 15;
    say(v, 'escape', { rolls, bias, bonus, pass, from });
    if (!pass) return;
    assert.ok(
      units.every((w) => !footprint(w.point, 2).some((p) => String(p) === String(from))) &&
        touching(v, from, 5),
    );
    t.point = from;
    v.on = null;
    captive = null;
  }
  function finish() {
    if (captive && u().actor.dead && !captive.v.consumed) {
      const v = captive.v;
      v.consumed = true;
      v.hp = Math.min(123, v.hp + 10);
      say(v, 'absorption-death', { hp: v.hp });
    }
  }
  return {
    units,
    enter,
    danger,
    opportunity,
    act,
    release,
    finish,
    held: () => !!captive,
    joined: () => activation,
    blocks: (p) => units.some((v) => footprint(v.point, 2).some((t) => String(t) === String(p))),
    report: () => ({ activation, units, poison: [...poison], grafted: captive?.v.id ?? null }),
  };
}
