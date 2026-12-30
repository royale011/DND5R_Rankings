// Independent check at the chosen T13 door only. Never award entry, combat,
// or rescue from expected values. Observe the selected worker before rolling.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { setup } from './lily_contact.mjs';
import { support } from './lily_gifts.mjs';

export function snapshot(task, tools, assist) {
  const a = task.who;
  const key =
    a.card.lock ??
    Object.keys(a.card.levels)
      .map((k) => tools[k])
      .find((v) => v?.trained && v.held);
  let bonus = a.card.skill[0];
  if (task.method === 'Tools') {
    assert.ok(key?.held && key.trained);
    const standard = a.card.stat[1] + 3;
    assert.equal(key.modifier, standard);
    bonus = key.sleight ? Math.max(standard, key.sleightMod ?? standard) : standard;
    if (key.sleight) assert.ok(task.aid);
    assert.equal(task.value, bonus);
  }
  const mind = a.card.levels.Fighter >= 2 && a.stock.wind > 0;
  const psionic = assist.psiCheck > 0;
  const boost = psionic ? 8 : mind ? 10 : assist.song ? 8 : 0;
  return [
    task.method,
    bonus,
    Number(task.aid),
    assist.spell,
    boost,
    Number(!mind && !psionic && assist.song > 0),
    Number(a.id === '0'),
  ];
}
export async function audit(game, root, packet, contract, ids) {
  const by = new Map(packet.rows.filter((t) => !t[1]).map((t) => [t[0], t]));
  const map = new Map(contract.grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const engines = JSON.parse(readFileSync(root + '/engines.json'));
  const items = [];
  for (const i of ids) {
    const [pro, co] = engines[i],
      address = root + '/' + pro;
    const engine = JSON.parse(readFileSync(address + '/' + co + '/field.json'));
    const hero = packet.rows[i];
    for (const wave of [1, 2]) {
      const counts = new Map();
      const add = (key, q) => {
        const id = JSON.stringify(key);
        const row = counts.get(id) ?? [0, 0, 0, 0, 0, 0];
        row[0]++;
        if (q.entered) row[q.tries]++;
        else row[4]++;
        row[5] += q.tries;
        counts.set(id, row);
      };
      for (let rep = 0; rep < 16; rep++)
        for (const [index, trio] of packet.teams.entries()) {
          const seed = 53000000 + 100000 * wave + 1000 * rep + index;
          const all = [hero, ...trio.map((k) => by.get(k))].map(([k, v, role, options], s) => [
            k,
            v,
            toolsOnBody(choose([k, v, role, options], seed, s), engine),
          ]);
          const base = all.map((t) => t[2]),
            chosen = all.map((q) => select(q, map, 'allThree'));
          const mind = support('repeat', base, chosen, engine);
          let step;
          const prepare = mind.prepare;
          mind.prepare = (c, task, tools, open) => {
            prepare(c, task, tools, open);
            assert.ok(c.actors.every((a) => !a.stock.song || a.card.levels.Bard >= 5));
            step = snapshot(task, tools, mind.stats);
          };
          const q = game.visit(base, seed, {
            ...setup(game.CONDITIONAL, 'ask'),
            inventory: engine.tools,
            mind,
            early: { waves: true },
          });
          assert.equal(q.door, Number(!!step));
          add(step ?? ['noAttempt', 0, 0, 0, 0, 0, 0], q);
        }
      for (const [k, g] of counts) items.push([i, wave, JSON.parse(k), g]);
    }
  }
  return items;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, source, contract, ids, output] = process.argv.slice(2);
  const read = (s) => JSON.parse(readFileSync(s));
  const game = await import(pathToFileURL(source));
  writeFileSync(
    output,
    JSON.stringify(await audit(game, root, read(p), read(contract), JSON.parse(ids))),
    { flag: 'wx' },
  );
}
