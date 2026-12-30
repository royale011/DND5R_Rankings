// Pair by actual batch, draw and ally lineup, before conditioning on any door outcome.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';

export const attributes = [
  'entered',
  'ended',
  'first',
  'second',
  'third',
  'fourth',
  'dead',
  'paid',
  'loss',
  'hitDice',
  'lost',
  'equal',
  'tools',
  'forced',
  'door',
  'doorSpent',
  'prepaid',
  'psiHit',
  'guideHit',
  'songHit',
];
export function strata(x, y) {
  assert.ok(x.length === y.length && x.length > 0);
  const rows = {};
  for (let i = 0; i < x.length; i++) {
    const [sx, ...v] = x[i],
      [sy, ...w] = y[i];
    assert.ok(sx === sy && v.length === attributes.length && w.length === attributes.length);
    const key = v[0] ? (w[0] ? 'both' : 'hero') : w[0] ? 'reserve' : 'neither';
    const row = (rows[key] ??= {
      n: 0,
      win: 0,
      lose: 0,
      same: 0,
      own: v.map(() => 0),
      ref: w.map(() => 0),
    });
    row.n++;
    const e = attributes.indexOf('equal');
    row[v[e] === w[e] ? 'same' : v[e] > w[e] ? 'win' : 'lose']++;
    for (let j = 0; j < v.length; j++) {
      row.own[j] += v[j];
      row.ref[j] += w[j];
    }
  }
  return rows;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, src, driver, contract, ids, mode, who, to] = process.argv.slice(2);
  const file = (f) => JSON.parse(readFileSync(f));
  const packet = file(p),
    plan = new Map(file(contract).grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const game = await import(pathToFileURL(src));
  const { runEpisode, row } = await import(pathToFileURL(driver));
  const quiet = await import(pathToFileURL(resolve(dirname(src), 'lily_panel.mjs')));
  const lookup = new Map(packet.rows.filter((t) => !t[1]).map((q) => [q[0], q]));
  const versions = file(root + '/engines.json');
  const out = [];
  for (const wave of [1, 2]) {
    let baseline;
    for (const i of JSON.parse(ids)) {
      const [prog, co] = versions[i],
        dir = root + '/' + prog;
      const engine = await game.native(dir, dir + '/' + co);
      const hero = packet.rows[i],
        results = [];
      for (let repeat = 0; repeat < 16; repeat++)
        for (const [j, trio] of packet.teams.entries()) {
          const seed = 53000000 + wave * 100000 + 1000 * repeat + j;
          const group = [hero, ...trio.map((k) => lookup.get(k))].map(([k, v, role, opt], idx) => [
            k,
            v,
            toolsOnBody(choose([k, v, role, opt], seed, idx), engine),
          ]);
          const paid = row();
          runEpisode(
            game,
            engine,
            quiet,
            group.map((q) => q[2]),
            group.map((q) => select(q, plan, 'allThree')),
            seed,
            who,
            mode,
            paid,
          );
          assert.equal(paid.n, 1);
          results.push([seed, ...attributes.map((k) => paid[k])]);
        }
      if (!baseline) {
        assert.equal(hero[0], 'Ref');
        baseline = results;
      } else out.push({ i, wave, who, mode, fields: attributes, rows: strata(results, baseline) });
    }
  }
  writeFileSync(to, JSON.stringify(out), { flag: 'wx' });
}
