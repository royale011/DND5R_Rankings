// Condition on a single opportunity, not on a successful entry. Integrate all
// d20 outcomes of the selected actor(s) against the very same continuation.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { setup, opening } from './lily_contact.mjs';
import { choose } from './lily_panel.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { empower } from './lily_pacing.mjs';
import { select } from './lily_tricks.mjs';

export function faces(bonus, advantage, dc = 15) {
  assert.ok(Number.isInteger(bonus) && Number.isInteger(dc) && typeof advantage === 'boolean');
  const lost = Math.min(20, Math.max(0, dc - 1 - bonus));
  return 400 - lost * (advantage ? lost : 20);
}
export function branch(actor) {
  return [actor.method, actor.who.id, actor.value ?? actor.who.card.skill[actor.index], actor.aid];
}
function verdict(v) {
  if (v.stage === 'pending') return [0, 0];
  const factor = v.stage === 'safe' ? 4 : 1;
  return [factor * (v.num ? 8 + v.num : 0), factor * 3 * v.num];
}
function stats() {
  return {
    n: 0,
    eligible: 0,
    actual: 0,
    expected: 0,
    quiet: 0,
    lost: 0,
    equal: 0,
    exactLost: 0,
    exactEqual: 0,
    quietLost: 0,
    quietEqual: 0,
    changed: 0,
    added: 0,
    tools: 0,
    breaks: 0,
  };
}
export async function analyze(game, room, quiet, root, packet, contract, indices, reps) {
  const by = new Map(packet.rows.filter((x) => !x[1]).map((x) => [x[0], x]));
  const plan = new Map(contract.grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const schedules = JSON.parse(readFileSync(root + '/engines.json')),
    loaded = new Map(),
    out = [];
  for (const i of indices) {
    const hero = packet.rows[i],
      [prog, co] = schedules[i];
    const address = prog + '/' + co;
    if (!loaded.has(address))
      loaded.set(address, await game.native(root + '/' + prog, root + '/' + address));
    const engine = loaded.get(address);
    for (let batch = 1; batch <= 2; batch++) {
      const totals = { heard: stats(), ask: stats(), backed: stats() },
        transitions = {};
      for (let rep = 0; rep < reps; rep++)
        for (const [t, trio] of packet.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + t;
          const group = [hero, ...trio.map((a) => by.get(a))].map(([k, v, role, options], z) => [
            k,
            v,
            toolsOnBody(choose([k, v, role, options], seed, z), engine),
          ]);
          const base = group.map((a) => a[2]);
          const chosen = group.map((a) => select(a, plan, 'allThree'));
          const cards = empower(chosen, engine, 'cooperate');
          let shared = null;
          for (const key of Object.keys(totals)) {
            const z = totals[key];
            const conditions = setup(game.CONDITIONAL, key);
            z.n++;
            const play =
              shared ?? opening(game, room, quiet, engine, base, chosen, cards, seed, conditions);
            const q = play.v;
            if (q.first) shared = play;
            const [lost, equal] = verdict(play);
            z.lost += lost;
            z.equal += equal;
            z.actual += q.entered;
            if (!q.door) continue;
            z.eligible++;
            assert.equal(q.tries, 1);
            const [method, id, mod, edge] = q.selected;
            const chance = faces(mod, edge);
            assert.ok(chance > 0);
            let branchResult = play;
            if (!q.entered) {
              // The only fork is a successful face of the same check, before
              // acknowledgement, with the same six seconds and costs.
              branchResult = opening(game, room, quiet, engine, base, chosen, cards, seed, {
                ...conditions,
                firstPass: true,
              });
              const after = branchResult.v;
              assert.deepEqual(after.selected, q.selected);
              assert.ok(after.entered && after.at === q.at + 24 && after.cost === q.cost);
            }
            const [x, y] = verdict(branchResult);
            z.expected += chance;
            z.exactLost += chance * x;
            z.exactEqual += chance * y;
            const tool = q.tool;
            // Same doorway and action. This contrast assumes a diversion
            // covers one physical attempt too, with the same sentry thereafter.
            const prior = tool ? faces(tool[2], tool[3]) : chance;
            z.quiet += prior;
            z.quietLost += prior * x;
            z.quietEqual += prior * y;
            if (method === 'Tools') {
              assert.deepEqual(tool, q.selected);
              z.tools++;
            } else {
              assert.ok(!q.solo);
              z.breaks++;
              if (!tool) {
                z.added++;
                continue;
              }
              z.changed++;
              const rule = JSON.stringify([tool[2], tool[3], mod, edge, id === tool[1]]);
              const bump = (transitions[rule] ??= { heard: 0, ask: 0, backed: 0 });
              bump[key]++;
            }
          }
        }
      out.push({ i, id: hero.slice(0, 3), batch, totals, transitions });
    }
  }
  return out;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, hook, grants, to, ids, reps] = process.argv.slice(2);
  const read = (f) => JSON.parse(readFileSync(f));
  const load = (x) => import(pathToFileURL(resolve(dirname(hook), x)).href);
  writeFileSync(
    to,
    JSON.stringify(
      await analyze(
        await load(hook),
        await load('../rescue/lily_panel.mjs'),
        await load('lily_panel.mjs'),
        root,
        read(p),
        read(grants),
        JSON.parse(ids),
        +reps,
      ),
    ),
    { flag: 'wx' },
  );
}
