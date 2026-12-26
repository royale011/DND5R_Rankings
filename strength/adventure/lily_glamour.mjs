// Keep all other portrait, spell and combat decisions on the same card.
// Use the alternative allowed Deception choice only for the local social comparison.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve, dirname } from 'node:path';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';

export function isolate(sheet, keepWis, keepTalk) {
  const x = sheet;
  assert.ok(x.levels.Ranger === 5 && x.stat[4] === 3 && x.stat[5] === -1);
  assert.deepEqual(x.skill.slice(8, 11), [5, 2, 2]);
  assert.ok(x.trained.includes('Persuasion') && !x.trained.includes('Deception'));
  const skill = x.skill.slice();
  if (!keepWis) for (const j of [8, 9, 10]) skill[j] -= 3;
  if (!keepTalk) {
    skill[8] -= 3;
    skill[9] += 3;
  }
  return {
    ...x,
    skill,
    trained: x.trained.map((t) => (!keepTalk && t === 'Persuasion' ? 'Deception' : t)),
  };
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, src, contract, mode, k, bools, ids, to] = process.argv.slice(2);
  const file = (f) => JSON.parse(readFileSync(f));
  const packet = file(p),
    plan = new Map(file(contract).grants.map(([key, v, p, c]) => [JSON.stringify([key, v, p]), c]));
  const game = await import(pathToFileURL(src));
  const { row, runEpisode } = await import(pathToFileURL(resolve(dirname(src), '../test.mjs')));
  const quiet = await import(pathToFileURL(resolve(dirname(src), 'lily_panel.mjs')));
  const lookup = new Map(packet.rows.filter((t) => !t[1]).map((q) => [q[0], q]));
  const i = packet.rows.findIndex((t) => t[0] === 'Ranger/Fey Wanderer/XPHB');
  assert.ok(i > 0);
  const [prog, co] = file(root + '/engines.json')[i],
    dir = root + '/' + prog;
  const engine = await game.native(dir, dir + '/' + co),
    hero = packet.rows[i];
  const out = [];
  for (const wave of JSON.parse(ids)) {
    const paid = row();
    for (let rep = 0; rep < 16; rep++)
      for (const [j, trio] of packet.teams.entries()) {
        const seed = 53000000 + wave * 100000 + 1000 * rep + j;
        const cards = [hero, ...trio.map((z) => lookup.get(z))].map(([name, v, role, opt], idx) => {
          let card = toolsOnBody(choose([name, v, role, opt], seed, idx), engine);
          if (idx === 0) card = isolate(card, ...JSON.parse(bools));
          return [name, v, card];
        });
        runEpisode(
          game,
          engine,
          quiet,
          cards.map((x) => x[2]),
          cards.map((x) => select(x, plan, 'allThree')),
          seed,
          k,
          mode,
          paid,
        );
      }
    out.push({ mode, k, wave, keep: JSON.parse(bools), paid });
  }
  writeFileSync(to, JSON.stringify(out), { flag: 'wx' });
}
