// Work backwards only for the audit. Player choices see a testimony, an observed
// recovery and four paintings, never the name or reward behind an unknown portrait.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { setup } from './lily_contact.mjs';

export const styles = ['known', 'unseen', 'observed', 'independent', 'withoutFace'];
export function decide(style, likeness) {
  assert.ok(styles.includes(style) && typeof likeness === 'boolean');
  const known = style === 'independent' || (style !== 'withoutFace' && likeness);
  return {
    identified: [true, true, true, known],
    inView: style !== 'unseen',
    infer: ['unseen', 'observed', 'withoutFace'].includes(style),
  };
}

const empty = () => ({
  n: 0,
  entered: 0,
  dead: 0,
  escape: 0,
  likeness: 0,
  unknown: 0,
  attempted: 0,
  paid: 0,
  loss: 0,
  hitDice: 0,
  pool: 0,
  first: 0,
  second: 0,
  third: 0,
  fourth: 0,
  anonymous: 0,
  awake: 0,
  lost: 0,
  equal: 0,
  shrineLost: 0,
  shrineEqual: 0,
});
export function visit(quiet, chosen, body, site, opener, seed, plan) {
  const result = quiet.encounter(chosen, body, { ...site, ...plan, opener }, seed, 'later', true);
  const day = result.beforeLong ?? result;
  const total = result.day.rescued;
  const used = day.used ?? result.spent;
  const stop = result.trace.findIndex((t) => t[1] === 'long-rest');
  const trail = stop < 0 ? result.trace : result.trace.slice(0, stop);
  const actions = trail.filter((e) => ['destroy', 'backlash'].includes(e[1]));
  const success = actions.filter((e) => e[1] === 'destroy').map((e) => e[3]);
  assert.deepEqual(success, [0, 1, 2, 3].slice(0, total));
  const called = actions.findIndex((e) => e[3] === 3);
  if (called >= 0 && !plan.identified[3]) {
    assert.ok(plan.infer && plan.inView);
    assert.deepEqual(
      actions
        .slice(0, called)
        .filter((e) => e[1] === 'destroy')
        .map((e) => e[3]),
      [0, 1, 2],
    );
    assert.equal(result.day.identified, 3);
  }
  assert.equal(actions.length, used.tried);
  return { total, called: called >= 0, used, unknown: !plan.identified[3] };
}

async function play(game, quiet, root, packet, contract, ids, mode, repeat) {
  const by = new Map(packet.rows.filter((x) => !x[1]).map((x) => [x[0], x]));
  const plan = new Map(contract.grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const schedules = JSON.parse(readFileSync(root + '/engines.json')),
    loaded = new Map(),
    out = [];
  for (const i of ids) {
    const hero = packet.rows[i],
      [prog, co] = schedules[i],
      addr = prog + '/' + co;
    if (!loaded.has(addr)) loaded.set(addr, await game.native(root + '/' + prog, root + '/' + addr));
    const engine = loaded.get(addr);
    for (let batch = 1; batch <= 2; batch++) {
      const totals = Object.fromEntries(styles.map((k) => [k, empty()]));
      for (let rep = 0; rep < repeat; rep++)
        for (const [t, trio] of packet.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + t;
          const group = [hero, ...trio.map((k) => by.get(k))].map(([k, v, a, opt], z) => [
            k,
            v,
            toolsOnBody(choose([k, v, a, opt], seed, z), engine),
          ]);
          const base = group.map((x) => x[2]),
            chosen = group.map((x) => select(x, plan, 'allThree'));
          let state;
          const route = {
            floor: true,
            ward: true,
            upstairs: false,
            questions: false,
            known: true,
            seen: true,
            light: true,
            reachable: true,
          };
          const early = {
            actions: 0,
            move: 6,
            checkMind: true,
            route,
            waves: { mode, clearance: 20, target: 'hold' },
          };
          const q = game.journey(
            engine,
            base,
            seed,
            'paired',
            { ...setup(game.CONDITIONAL, 'ask'), early, members: chosen },
            (x) => {
              state = x;
            },
          );
          for (const k of styles) totals[k].n++;
          if (!q.entered) continue;
          assert.ok(
            q.intro.heard &&
              q.local &&
              state &&
              state.site.now === state.postAt + q.wait + 726 &&
              !q.opener.released,
          );
          // Only in the independently certified all-clear condition. The extra ten
          // minutes and the actual wait for a stable patient remain on the clock.
          const cache = new Map();
          for (const style of styles) {
            const g = totals[style],
              rule = decide(style, !!q.intro.recognized);
            const key = JSON.stringify(rule);
            if (!cache.has(key))
              cache.set(key, visit(quiet, chosen, state.hand, state.site, q.opener, seed, rule));
            const { total, used, called, unknown } = cache.get(key);
            g.entered++;
            g.dead += q.dead;
            g.escape += q.departed;
            g.likeness += Number(!unknown);
            g.unknown += Number(unknown);
            g.attempted += Number(unknown && called);
            g.paid += used.tried;
            g.loss += used.injury;
            g.hitDice += used.hd;
            g.pool += used.pool;
            g.awake += Number(q.wait > 0);
            g.anonymous += Number(unknown && total === 4);
            for (const key of ['first', 'second', 'third', 'fourth'].slice(0, total)) g[key]++;
            const lost = total ? (8 + total) * 4 : 0;
            g.lost += lost;
            g.equal += 12 * total;
            g.shrineLost += lost - 3 * Number(total === 4);
            g.shrineEqual += 12 * total - 9 * Number(total === 4);
          }
        }
      out.push({ i, id: hero.slice(0, 3), batch, totals });
    }
  }
  return out;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, source, contract, ids, mode, reps, output] = process.argv.slice(2);
  const read = (s) => JSON.parse(readFileSync(s));
  const game = await import(pathToFileURL(source));
  const quiet = await import(pathToFileURL(resolve(dirname(source), 'lily_panel.mjs')));
  writeFileSync(
    output,
    JSON.stringify(await play(game, quiet, root, read(p), read(contract), JSON.parse(ids), mode, +reps)),
    { flag: 'wx' },
  );
}
