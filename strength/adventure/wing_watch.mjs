// B12 has two independent views and two separate recharge clocks.
// Both guards use the last square they saw. No tracking through stone.
import assert from 'node:assert/strict';
import { data, toFeet, near, footprint } from './dens_board.mjs';
import { pointAt } from './dens_inbound.mjs';
import { chase } from './dens_foes.mjs';
import { stream } from './contest_rounds.mjs';
export function keepWatch(h, form, world) {
  const { rule, seed, clock } = h,
    a = form.actor;
  const random = stream(seed);
  const posts = data.sentries.map((p, k) => ({
    k,
    cell: toFeet(p),
    charged: true,
    last: null,
    poison: false,
  }));
  const log = [];
  const sees = (k, p, d = 60) => near(rule, posts[k].cell, 2, p, d);
  const view = (i) => {
    const p = pointAt(i, form.active());
    for (const g of posts) if (sees(g.k, p)) g.last = i;
  };
  function cloud(g, p, key, row) {
    const die = (tag) => random(tag, 20);
    const score = form.save();
    const d = die(key + '/save');
    const ds = Array.from({ length: 8 }, () => random(key + '/damage', 6));
    const fail = d + score < 15;
    const amount = Math.floor(ds.reduce((x, y) => x + y, 0) / (fail ? 1 : 2));
    const hit = { d, ds, score, amount, fail, before: a.hp, buffer: a.temp, con: a.con || null };
    world(() => {
      g.charged = false;
      g.poison = fail;
      if (form.wizard) form.endFocus();
      const test = (dc) => {
        const r = die(key + '/con');
        hit.test = { r, dc, score };
        return r + score >= dc;
      };
      a.hit(amount, { die: (n) => random(key + '/extra', n), test });
    });
    hit.after = a.hp;
    hit.temp = a.temp;
    hit.focus = a.con || null;
    row.hit = hit;
  }
  function act(i, round) {
    for (const g of posts) {
      if (!a.hp) break;
      const k = g.k;
      g.poison = false;
      const row = {
        at: clock(),
        i,
        k,
        round,
        from: g.cell,
        last: g.last,
        trail: null,
        recharge: null,
        hit: null,
      };
      log.push(row);
      const p = pointAt(i, form.active());
      const tag = 'wing/' + round + '/' + k;
      if (!g.charged) {
        const face = (row.recharge = random(tag + '/recharge', 6));
        if (face >= 5) g.charged = true;
      }
      if (g.last === null) continue;
      if (!sees(k, p) && !h.situation.wing.hold) {
        const block = new Set(footprint(posts[1 - k].cell, 2).map(String));
        const result = chase(rule, g.cell, 2, pointAt(g.last, true), 5, 40, block, 'plant');
        assert.ok(!result.cut);
        g.cell = result.cells.at(-1);
        row.trail = result;
      }
      if (!sees(k, p)) continue;
      g.last = i;
      if (g.charged) {
        const key = round === 0 ? 'inbound' : round === 1 ? 'owl/reply/' + k : tag;
        cloud(g, p, key, row);
      } else assert.ok(!sees(k, p, 10), 'unresolved melee');
    }
  }
  return {
    act,
    view,
    log,
    poison: () => posts.some((x) => x.poison),
    visible: (i) => posts.some((x) => sees(x.k, pointAt(i, true))),
  };
}
