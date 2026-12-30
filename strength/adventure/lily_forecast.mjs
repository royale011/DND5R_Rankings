import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve, dirname } from 'node:path';
import assert from 'node:assert/strict';
import { Foresight, measures } from './lily_foresight.mjs';
import { choose } from './lily_panel.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { select } from './lily_tricks.mjs';
import { refresh } from './lily_augment.mjs';
import { trace } from './lily_skills.mjs';
import { walking } from './lily_walkout.mjs';
const empty = () => ({
  n: 0,
  entered: 0,
  cleared: 0,
  help: 0,
  knows: 0,
  dead: 0,
  missingHP: 0,
  spellCost: 0,
  down: 0,
  rounds: 0,
  active: 0,
  full: 0,
  freed: 0,
  first: 0,
  equal: 0,
  lost: 0,
  checks: 0,
  hurt: 0,
  spentLevels: 0,
  changed: 0,
  earlier: 0,
  later: 0,
  more: 0,
  less: 0,
  ...Object.fromEntries(measures.map((k) => [k, 0])),
});
const read = (f) => JSON.parse(readFileSync(f));
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, src, driver, contract, index, mode, holder, list, rep, dest] = process.argv.slice(2);
  const group = read(p),
    schedule = read(root + '/engines.json');
  const grant = new Map(
    read(resolve(dirname(dest), 'grants')).proofs.map((q) => [q.i + '/' + q.proof, q]),
  );
  const books = new Map(read(contract).grants.map(([n, v, h, c]) => [JSON.stringify([n, v, h]), c]));
  const game = await import(pathToFileURL(src));
  const { row, runEpisode } = await import(pathToFileURL(driver));
  const room = await import(pathToFileURL(resolve(dirname(src), 'lily_panel.mjs')));
  const by = new Map(group.rows.filter((t) => !t[1]).map((q) => [q[0], q]));
  const indices = new Map(group.rows.map((q, i) => [q, i]));
  const road = walking(mode, 30);
  const i = Number(index),
    hero = group.rows[i],
    [key, co] = schedule[i];
  const engine = await game.native(root + '/' + key, root + '/' + key + '/' + co);
  let ep, forecast, trail;
  const ops = {
    ...game,
    journey(...a) {
      a[4] = { ...a[4], forecast };
      ep = game.journey(...a);
      return ep;
    },
  };
  const quiet = {
    encounter(cards, body, site, seed, action, log) {
      const y = room.encounter(
        cards,
        body,
        { ...site, forecast, policy: 'cooperate' },
        seed,
        action,
        log,
      );
      trail = trace(y, cards, ep, engine, seed, road);
      return y;
    },
  };
  const profiles = ['none', ...JSON.parse(list)],
    out = [];
  for (const wave of [1, 2]) {
    const totals = Object.fromEntries(
      ['team', 'team3'].map((k) => [k, Object.fromEntries(profiles.map((p) => [p, empty()]))]),
    );
    for (let t = 0; t < Number(rep); t++)
      for (const [j, trio] of group.teams.entries()) {
        const seed = 53000000 + wave * 100000 + 1000 * t + j;
        const crew = [hero, ...trio.map((k) => by.get(k))].map((a, id) => {
          const [n, v, role, picks] = a;
          return [n, v, refresh(toolsOnBody(choose(a, seed, id), engine), indices.get(a), grant, engine)];
        });
        const base = crew.map((t) => t[2]),
          chosen = crew.map((t) => select(t, books, 'allThree'));
        const no = {};
        for (const arm of profiles) {
          let opening, result;
          for (const k of ['team', 'team3']) {
            const q = totals[k][arm];
            if (!opening || (opening.door && !opening.entered)) {
              opening = row();
              trail = null;
              forecast = new Foresight(seed, holder, arm);
              runEpisode(ops, engine, quiet, base, chosen, seed, k, mode, opening);
              result = {
                ...forecast.stats,
                n: 1,
                entered: ep.entered,
                cleared: ep.local,
                help: ep.intro.limited,
                knows: ep.intro.ilmar,
                dead: ep.dead,
                missingHP: ep.hpLost ?? 0,
                spellCost: ep.spent,
                down: ep.down,
                rounds: ep.rounds,
                active: ep.active,
                full: trail?.fourth ?? 0,
                freed: trail?.freed ?? 0,
                first: trail?.first ?? 0,
                equal: trail?.equal ?? 0,
                lost: trail?.lost ?? 0,
                checks: trail?.attempts ?? 0,
                hurt: trail?.injury ?? 0,
                spentLevels: trail?.spells ?? 0,
              };
            }
            if (arm === 'none') no[k] = result;
            for (const f in result) q[f] += result[f];
            q.changed += Number(result.equal !== no[k].equal);
            q.earlier += Number(result.entered > no[k].entered);
            q.later += Number(result.entered < no[k].entered);
            q.more += Number(result.equal > no[k].equal);
            q.less += Number(result.equal < no[k].equal);
          }
        }
      }
    out.push({ i, wave, mode, holder, totals });
  }
  writeFileSync(dest, JSON.stringify(out), { flag: 'wx' });
}
