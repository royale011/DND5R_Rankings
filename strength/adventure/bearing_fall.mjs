// Resolve a fall on the living participant. The comparison changes what
// sentries do, never the already rolled hit or the party's information.
import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { acid, solid, near, track, zones } from './dens_board.mjs';
const W = 'wizard';
const ref = 'project:2D-fallen-scout';
export function aftermath(h, form, watch, world) {
  const a = form.actor,
    { clock, at, rule } = h,
    roll = stream(h.seed);
  const t = () => h.leaseFor(W);
  let prone = false,
    lift = null,
    stood = null,
    attempt = false;
  const ready = (o) => o.actorId === W && attempt && h.able(W) && !!t();
  const pay = () => ({ ok: true, apply: true });
  const stand = h.action(
    'scout-stand',
    ref,
    (o) => (ready(o) && prone && t().movement - t().moved >= 15 ? [{ channel: 'movement' }] : []),
    pay,
    (ctx) => {
      assert.equal(a.p.speed, 30);
      t().moved += 15;
      prone = false;
      stood = ctx.actionId;
    },
  );
  const up = h.action(
    'scout-lift',
    ref,
    (o) =>
      ready(o) && stood && !lift && form.active() && t().movement - t().moved >= 5
        ? [{ channel: 'movement' }]
        : [],
    pay,
    (ctx) => {
      t().moved += 5;
      lift = ctx.actionId;
    },
  );
  function settle(s, r) {
    stood = lift = null;
    const start = clock(),
      p = track[r.i],
      wet = acid(p),
      cfg = h.situation.loss,
      sentries = watch.posts;
    const index = s.session.audit().length,
      events = [];
    const poison = () => sentries.some((g) => g.poison);
    const now = () => [a.hp, a.failures, a.successes, a.stable, a.dead, poison()];
    const see = (g) => near(rule, g.cell, 2, p, 60);
    const original = structuredClone(sentries);
    const down = (type, meta, fn) => {
      const before = now();
      world(fn);
      events.push([clock(), type, meta, before, now()]);
    };
    assert.ok(
      !form.wizard &&
        !form.active() &&
        !a.hp &&
        !a.dead &&
        !a.temp &&
        !a.con &&
        !a.stable &&
        !a.failures &&
        !a.successes,
    );
    assert.ok(r.outcome === 'down' && at(W) === zones[r.i] && !solid(p) && sentries.some(see));
    down('drop', { from: [p[0], p[1], 5], to: p, wet }, () => {
      form.lost();
      prone = true;
    });
    function damage(n) {
      if (a.hp > 0) {
        a.hit(n, {});
        return;
      }
      a.stable = false;
      a.dead = ++a.failures >= 3 || n >= a.p.hp;
    }
    function burn(j) {
      const vals = [roll('bearing/' + j + '/acid', 10), roll('bearing/' + j + '/acid', 10)];
      down('acid', { j, vals }, () => damage(vals[0] + vals[1]));
    }
    if (wet) burn(0);
    const last = r.watch.at(-1);
    function guard(j, from) {
      for (const g of sentries.slice(from)) {
        if (a.dead) break;
        const key = 'bearing/' + j + '/guard/' + g.k;
        const die = g.charged ? null : roll(key + '/recharge', 6);
        const info = { j, k: g.k, die, visible: see(g), hit: null };
        down('guard', info, () => {
          g.poison = false;
          if (die >= 5) g.charged = true;
          // Pressure only. No new movement, no blind pursuit, no
          // melee inferred from a ranged contact.
          if (cfg.fire && info.visible && g.charged) {
            g.charged = false;
            const face = roll(key + '/save', 20),
              mod = a.p.save[2];
            const ds = Array.from({ length: 8 }, () => roll(key + '/damage', 6));
            g.poison = face + mod < 15;
            const amount = Math.floor(ds.reduce((x, y) => x + y, 0) / (g.poison ? 1 : 2));
            damage(amount);
            info.hit = { face, mod, ds, amount };
          }
        });
      }
    }
    guard(0, last.k + 1);
    const advance = (at) => {
      assert.ok(at >= clock() && at < r.night);
      s.session.advanceTo(at);
    };
    const first = s.session.nextOwnTurnAt(W);
    assert.equal(first, start + (r.join.first ? 6 : 0));
    let wake = null,
      hours = null;
    for (let j = 1; !a.dead && a.hp === 0; j++) {
      assert.ok(j <= 8);
      advance(first + 6 * (j - 1));
      if (wet && !cfg.saveFirst) burn(j);
      if (!a.dead && !a.stable) {
        const face = roll('bearing/' + j + '/save', 20);
        down('save', { j, face }, () => {
          if (face === 20 && !poison()) {
            a.hp = 1;
            a.successes = 0;
            a.failures = 0;
          } else {
            if (face >= 10) a.successes++;
            else a.failures += face === 1 ? 2 : 1;
            if (a.successes === 3) {
              a.stable = true;
              a.successes = 0;
              a.failures = 0;
            }
            if (a.failures >= 3) a.dead = true;
          }
        });
      }
      if (wet && cfg.saveFirst && !a.dead) burn(j);
      if (a.hp) {
        wake = 'immediate';
        break;
      }
      if (a.stable && !wet && !cfg.fire) {
        // This clock is conditional. No new HP, guard movements or
        // communications are posited while the party cannot observe it.
        hours = roll('bearing/stable', 4);
        break;
      }
      if (!a.dead) {
        if (!r.join.first) advance(first + 6 * j);
        guard(j, 0);
        if (a.stable && !a.dead) break;
      }
    }
    const end = () => ({
      events,
      original,
      wake,
      hours,
      canWakeAt: hours ? clock() + hours * 3600 : null,
      prone,
      stood,
      lift,
      at: clock(),
      condition: now(),
      where: at(W),
      wild: a.wild,
      slots: [...a.slots],
      temp: a.temp,
      receipts: s.session
        .audit()
        .slice(index)
        .filter((x) => x.type === 'completion' && x.actorId === W)
        .map((x) => [x.at, x.actionId, x.adapterId, x.channel, x.declaration.to ?? null]),
      faults: s.session.assessment().executionFaults,
    });
    attempt = wake === 'immediate';
    return {
      end,
      wake,
      choose: (v) =>
        v.attempts.find(
          (d) => d.adapterId === (prone ? stand.id : !form.active() ? 'wing-shift' : up.id),
        ),
      airborne: () => !!lift,
    };
  }
  return { adapters: [stand, up], settle };
}
