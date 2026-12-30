import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { setup } from './lily_contact.mjs';
import { book } from './lily_mind.mjs';
import { decide, visit } from './lily_pattern.mjs';

const row = () => ({
  n: 0,
  entered: 0,
  found: 0,
  identity: 0,
  onlyCover: 0,
  door: 0,
  repeated: 0,
  checks: 0,
  seconds: 0,
  tools: 0,
  forced: 0,
  atDoor: 0,
  self: 0,
  helped: 0,
  firstTry: 0,
  prepaid: 0,
  dead: 0,
  escape: 0,
  ended: 0,
  paid: 0,
  loss: 0,
  hitDice: 0,
  first: 0,
  second: 0,
  third: 0,
  fourth: 0,
  lost: 0,
  equal: 0,
  ...book('old').stats,
});

export function runEpisode(game, engine, quiet, base, chosen, seed, arm, mode, g) {
  const mind = book(arm);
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
  let state;
  const q = game.journey(
    engine,
    base,
    seed,
    'paired',
    { ...setup(game.CONDITIONAL, 'ask'), mind, early, members: chosen },
    (x) => {
      state = x;
    },
  );
  const t = q.intro;
  g.n++;
  g.found += t.found;
  g.identity += t.ilmar;
  g.onlyCover += t.limited;
  g.door += t.door;
  g.checks += t.tries;
  g.seconds += t.tries * 6;
  g.repeated += Number(t.tries > 1);
  g.tools += Number(t.usingTools === 1);
  g.forced += Number(t.door && !t.usingTools);
  g.self += Number(mind.payer === '0');
  g.helped += Number(mind.payer !== null && mind.payer !== '0');
  for (const [k, v] of Object.entries(mind.stats)) g[k] += v;
  assert.ok(t.tries <= mind.attempts);
  if (!q.entered) return;
  assert.ok(t.heard && t.tries > 0);
  g.entered++;
  g.firstTry += Number(t.tries === 1);
  const paid = Object.entries(mind.stats)
    .filter(([k]) => k.endsWith('Spent') && k !== 'introSpent')
    .reduce((n, [, c]) => n + c, 0);
  assert.equal(
    paid,
    q.opener.prepaid.reduce((a, b) => a + b, 0),
  );
  g.atDoor += Number(paid > 0);
  g.prepaid += paid;
  g.dead += q.dead;
  g.escape += q.departed;
  if (!q.local) return;
  g.ended++;
  assert.ok(state && state.site.now === state.postAt + q.wait + 726);
  const { used, total } = visit(
    quiet,
    chosen,
    state.hand,
    state.site,
    q.opener,
    seed,
    decide('observed', !!t.recognized),
  );
  g.paid += used.tried;
  g.loss += used.injury;
  g.hitDice += used.hd;
  for (const k of ['first', 'second', 'third', 'fourth'].slice(0, total)) g[k]++;
  g.lost += total ? 4 * (total + 8) : 0;
  g.equal += 12 * total;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, source, contract, ids, mode, reps, output, arms] = process.argv.slice(2);
  const read = (s) => JSON.parse(readFileSync(s));
  const game = await import(pathToFileURL(source));
  const quiet = await import(pathToFileURL(resolve(dirname(source), 'lily_panel.mjs')));
  const packet = read(p),
    plan = new Map(read(contract).grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const by = new Map(packet.rows.filter((x) => !x[1]).map((x) => [x[0], x]));
  const schedules = read(root + '/engines.json'),
    loaded = new Map(),
    out = [];
  const list = JSON.parse(arms);
  for (const i of JSON.parse(ids)) {
    const hero = packet.rows[i],
      [prog, co] = schedules[i],
      addr = prog + '/' + co;
    if (!loaded.has(addr)) loaded.set(addr, await game.native(root + '/' + prog, root + '/' + addr));
    const engine = loaded.get(addr);
    for (let batch = 1; batch <= 2; batch++) {
      const totals = Object.fromEntries(list.map((k) => [k, row()]));
      for (let rep = 0; rep < +reps; rep++)
        for (const [t, trio] of packet.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + t;
          const crew = [hero, ...trio.map((k) => by.get(k))].map(([k, v, a, opt], z) => [
            k,
            v,
            toolsOnBody(choose([k, v, a, opt], seed, z), engine),
          ]);
          const base = crew.map((x) => x[2]),
            chosen = crew.map((x) => select(x, plan, 'allThree'));
          // In the paired 1/3-attempt test neither player sees how long the
          // opening will last. The path forks only after a failed door check.
          if (list.length === 2 && list[0] === 'team' && list[1] === 'team3') {
            const attempt = row();
            runEpisode(game, engine, quiet, base, chosen, seed, 'team', mode, attempt);
            const again = attempt.door && !attempt.entered;
            for (const k in attempt) {
              totals.team[k] += attempt[k];
              if (!again) totals.team3[k] += attempt[k];
            }
            if (again) runEpisode(game, engine, quiet, base, chosen, seed, 'team3', mode, totals.team3);
          } else
            for (const arm of list)
              runEpisode(game, engine, quiet, base, chosen, seed, arm, mode, totals[arm]);
        }
      out.push({ i, id: hero.slice(0, 3), batch, totals });
    }
  }
  writeFileSync(output, JSON.stringify(out), { flag: 'wx' });
}
