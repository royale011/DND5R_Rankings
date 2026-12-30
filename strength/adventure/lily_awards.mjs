// Profile choices, play and the observation clock are separate from benefit weights.
// Write the final portrait masks, not instructions for the party to maximize the result.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { BASE, encounter, choose } from './lily_panel.mjs';
import { toolsOnBody, repeats } from './lily_dispatch.mjs';
import { completed, lead } from './lily_window.mjs';

export const cuts = [60, 180, 300, 600];
const releasedOrder = (n) => (1 << n) - 1;

export function masks(v, link, team, seed) {
  if (v.started) {
    // On this particular route every subject was identified. Falthrax first,
    // then the three other known portraits. This shortcut is invalid in a
    // blind attempt, where the actor does not know each person's identity.
    assert.equal(v.lost, 8 * Number(v.recovered > 0) + v.recovered);
    assert.equal(v.equal, 3 * v.recovered);
    return { state: 'secured', progress: releasedOrder(v.recovered) };
  }
  if (!v.departed || !v.local || v.dead || v.down) return { state: 'unmeasured' };
  const { site, postAt, hand } = link;
  assert.equal(site.now, postAt + 726);
  const progress = {};
  for (const [label, cost] of Object.entries(lead)) {
    const history = encounter(team, hand, { ...BASE, now: postAt + cost }, seed, 'available', true);
    const records = history.trace;
    const targets = records.filter((q) => q[1] === 'destroy').map((q) => q[3]);
    assert.ok(targets.every((n, i) => n === i));
    for (const seconds of cuts) {
      const y = completed(records, postAt, seconds);
      const n = y.equal / 3;
      assert.ok(Number.isInteger(n) && y.first === Number(n > 0) && y.lost === 8 * y.first + n);
      progress[label + seconds] = releasedOrder(n);
    }
  }
  return { state: 'open', progress };
}

function add(bucket, key) {
  bucket[key] = (bucket[key] ?? 0) + 1;
}

export async function trials(root, packet, game, number, stride, first = 1, last = 2) {
  const plans = JSON.parse(readFileSync(root + '/engines.json'));
  assert.equal(packet.rows.length, 570);
  assert.equal(packet.teams.length, 286);
  const by = new Map(packet.rows.filter((x) => !x[1]).map((row) => [row[0], row]));
  const loaded = new Map();
  const out = [];
  for (let i = number; i < packet.rows.length; i += stride) {
    const hero = packet.rows[i],
      [program, co] = plans[i];
    const variant = program + '/' + co;
    if (!loaded.has(variant))
      loaded.set(variant, await game.native(root + '/' + program, root + '/' + variant));
    const engine = loaded.get(variant);
    for (let batch = first; batch <= last; batch++) {
      const secured = {},
        open = {};
      let missing = 0,
        entered = 0,
        flight = 0,
        awake = 0;
      for (let rep = 0; rep < repeats; rep++)
        for (const [t, trio] of packet.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + t;
          const roster = [hero, ...trio.map((k) => by.get(k))].map((row, j) =>
            toolsOnBody(choose(row, seed, j), engine),
          );
          let link;
          const v = game.journey(engine, roster, seed, 'paired', game.CONDITIONAL, (x) => {
            link = x;
          });
          entered += v.entered;
          flight += v.departed;
          const { state, progress } = masks(v, link, roster, seed);
          if (state === 'secured') add(secured, progress);
          else if (state === 'open') {
            awake++;
            for (const [condition, value] of Object.entries(progress))
              add((open[condition] ??= {}), value);
          } else missing++;
        }
      out.push({ i, key: hero.slice(0, 3), batch, entered, flight, awake, missing, secured, open });
    }
  }
  return out;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [base, file, hook, out, number, stride] = process.argv.slice(2);
  const game = await import(pathToFileURL(hook).href);
  writeFileSync(
    out,
    JSON.stringify(await trials(base, JSON.parse(readFileSync(file)), game, +number, +stride)),
    { flag: 'wx' },
  );
}
