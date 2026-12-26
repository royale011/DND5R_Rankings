import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
import { native, journey } from './lily_engagement.mjs';
import { choose } from './lily_panel.mjs';

export const measures = [
  'entered',
  'all',
  'withdrawAll',
  'lost',
  'equal',
  'withdrawLost',
  'withdrawEqual',
  'afterAll',
  'afterLost',
  'afterEqual',
];
export const repeats = 16;

export function toolsOnBody(c, inventory) {
  const grant = inventory.extra[c.proof];
  if (!grant) return c;
  if (grant.athleticFlair !== undefined) {
    assert.equal(c.levels.Fighter, 5);
    assert.equal(grant.athleticFlair, Math.max(1, c.stat[5]));
    assert.equal(c.skill[0], c.stat[0] + 3);
    const skill = c.skill.slice();
    skill[0] += grant.athleticFlair;
    return { ...c, skill };
  }
  return { ...c, lock: { ...grant, held: true, trained: true, modifier: c.skill[2] } };
}

function condition(game, seed, row, companions) {
  const subject = toolsOnBody(choose(row, seed, 0), game);
  return journey(game, [subject, ...companions], seed, 'paired');
}

// One independent observation for each common start. Sums of squares are
// taken inside each fixed trio, not across a mix of team compositions.
export function sample(row, packet, by, { game, ref }, pass, large) {
  const total = {},
    baseline = {},
    variance = {},
    differs = {};
  const m = large ? repeats : 1;
  for (const [t, trio] of packet.teams.entries()) {
    const delta = {},
      squared = {};
    for (let j = 0; j < m; j++) {
      const seed = large ? 53000000 + 100000 * pass + 1000 * j + t : 51238000 + 1000 * pass + t;
      try {
        const crew = trio.map((name, k) => toolsOnBody(choose(by.get(name), seed, k + 1), game));
        if (!ref.has(seed)) ref.set(seed, condition(game, seed, by.get('Ref'), crew));
        const a = condition(game, seed, row, crew),
          b = ref.get(seed);
        for (const k of Object.keys(a)) {
          assert.ok(Number.isSafeInteger(a[k]) && a[k] >= 0, k);
          total[k] = (total[k] ?? 0) + a[k];
          baseline[k] = (baseline[k] ?? 0) + b[k];
        }
        for (const k of measures) {
          const x = a[k] - b[k];
          delta[k] = (delta[k] ?? 0) + x;
          squared[k] = (squared[k] ?? 0) + x * x;
          differs[k] = (differs[k] ?? 0) + Number(x !== 0);
        }
      } catch (e) {
        throw new Error(JSON.stringify([row[0], row[1], seed]), { cause: e });
      }
    }
    for (const k of measures) variance[k] = (variance[k] ?? 0) + (m * squared[k] - delta[k] ** 2);
  }
  return { pass, large, total, baseline, variance, differs };
}

export async function dispatch(base, packet, step, stride, debug = false) {
  const plans = JSON.parse(readFileSync(base + '/engines.json'));
  assert.equal(packet.rows.length, plans.length);
  assert.equal(plans.length, 570);
  assert.equal(packet.teams.length, 286);
  assert.ok(Number.isInteger(step) && Number.isInteger(stride) && step >= 0 && step < stride);
  const by = new Map(packet.rows.filter(([k, v]) => !v).map((r) => [r[0], r]));
  const engines = new Map(),
    results = [];
  for (let i = step; i < plans.length; i += stride) {
    const [program, chapter] = plans[i],
      key = program + '/' + chapter;
    const row = packet.rows[i];
    if (!engines.has(key))
      engines.set(key, { game: await native(base + '/' + program, base + '/' + key), ref: new Map() });
    try {
      const item = [];
      for (const large of [false, true])
        for (const b of [1, 2]) item.push(sample(row, packet, by, engines.get(key), b, large));
      results.push({ index: i, key: row.slice(0, 3), program, chapter, item });
    } catch (e) {
      if (!debug) throw e;
      results.push({
        index: i,
        key: row.slice(0, 3),
        error: e.message,
        stack: e.cause?.stack?.split('\n').slice(0, 7),
      });
    }
  }
  return results;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [base, file, out, i, n, mode] = process.argv.slice(2);
  const packet = JSON.parse(readFileSync(file));
  const items = await dispatch(base, packet, +i, +n, mode === 'probe');
  writeFileSync(out, JSON.stringify(items), { flag: 'wx' });
}
