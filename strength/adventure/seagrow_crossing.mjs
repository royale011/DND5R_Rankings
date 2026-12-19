import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const root = resolve(process.argv[2]),
  worker = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { paths, rows, previous } = JSON.parse(readFileSync(resolve(root, 'targets.json')));
const cache = {};
for (const [key, name] of Object.entries(paths))
  cache[key] = await import(pathToFileURL(resolve(root, name, 'adventure/fungi.mjs')));
const results = [];
for (let j = worker; j < previous.length; j += n) {
  const { index, blade: prior } = previous[j];
  const { key, seed, geometry, policy, pursuit, armor } = rows[index];
  const driver = cache[key];
  const t = driver.openFungi({
    level: 2,
    seed,
    geometry,
    policy,
    pursuit,
    blockage: 'book',
    gift: 'book',
    observeUntil: 36 * 3600,
  });
  const r = driver.playFungi(t, { armor, departure: 'stable' });
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!r.coverage.testingOnly);
  const audit = t.session.audit();
  const moves = audit.filter((e) => e.detail?.through && e.detail?.action === 'movement');
  for (const { detail: d, before } of moves) {
    assert.equal(pursuit, 'active');
    assert.ok(d.feet <= d.limit + 1e-7);
    assert.ok(Math.abs(d.feet - 5 - Math.hypot(d.to[0] - d.from[0], d.to[1] - d.from[1])) < 1e-7);
    assert.equal(d.extra, 5);
    assert.ok(t.player.ids.includes(d.through));
    const person = before[d.through].state;
    assert.equal(person.hp, 0);
    assert.equal(person.dead, false);
  }
  const x = {
    opened: r.openedAt,
    verified: r.battle.verifiedFinish,
    rounds: r.battle.rounds,
    active: r.battle.active,
    hp: t.day.party.map((a) => ({ hp: a.hp, dead: !!a.dead, stable: !!a.stable })),
    received: r.giftAt,
    delivered: r.tarakAt,
    at: r.at,
    shots: audit.filter((e) => e.detail?.action === 'Shortbow').length,
    loan: r.loans.budgetCp,
  };
  if (!moves.length) for (const [k, v] of Object.entries(x)) assert.deepEqual(v, prior[k], index + ' ' + k);
  if (r.giftAt !== null) {
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.midnight.points, 0);
  }
  results.push({ index, cross: moves.length, first: moves[0]?.at ?? null, outcome: x });
}
writeFileSync(resolve(root, 'worker-' + worker + '.json'), JSON.stringify(results), { flag: 'wx' });
