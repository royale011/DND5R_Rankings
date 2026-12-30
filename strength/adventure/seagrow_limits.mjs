// Keep each combat on its own original seed. A changed strategy is offered
// before the first turn, never unlocked by failing or by observing a cutoff.
import { strict as assert } from 'node:assert';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const root = resolve(process.argv[2]),
  worker = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { parents, paths, rows, limit } = JSON.parse(readFileSync(resolve(root, 'inputs.json')));
const cache = {};
for (const [mode, data] of Object.entries({ original: parents, ...paths }))
  for (const [key, name] of Object.entries(data)) {
    const path = resolve(root, mode === 'original' ? '..' : '.', name, 'adventure/fungi.mjs');
    const driver = await import(pathToFileURL(path));
    cache[mode + key] = { driver, name };
  }
function play(c, mode) {
  const { driver, name } = cache[mode + c.key];
  const { seed, geometry, policy, pursuit, armor } = c;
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
  const count = audit.filter((e) => e.detail?.decision?.purpose === 'enter-range').length;
  for (const [j, e] of audit.entries()) {
    if (e.detail?.decision?.purpose !== 'enter-range') continue;
    const v = e.detail.observation;
    assert.equal(mode, 'step');
    const movement = audit[j + 1]?.detail;
    assert.equal(movement?.action, 'approach');
    assert.ok(movement.movementCost > 0 && movement.movementCost <= v.movement + 1e-7);
    const next = audit[j + 2]?.detail;
    assert.equal(next?.actorId, v.actorId);
    assert.equal(next?.decision?.kind, 'cast');
  }
  const result = {
    opened: r.openedAt,
    verified: r.battle.verifiedFinish,
    rounds: r.battle.rounds,
    active: r.battle.active,
    hp: t.day.party.map((a) => ({ hp: a.hp, dead: !!a.dead, stable: !!a.stable })),
    received: r.giftAt,
    delivered: r.tarakAt,
    at: r.at,
  };
  if (r.giftAt !== null) {
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.midnight.points, 0);
    assert.equal(r.goals.onward.tarakAt, r.tarakAt);
  }
  const trace = () => JSON.parse(JSON.stringify(audit).replaceAll(name, 'EDITION'));
  return { result, count, trace };
}
function replay(index) {
  const c = rows[index];
  let extension = null,
    prefix = null;
  if (c.rounds === 24) {
    const old = play(c, 'original');
    for (const [k, v] of Object.entries(old.result)) assert.deepEqual(v, c[k], k);
    const later = play(c, 'extension');
    const a = old.trace(),
      b = later.trace();
    const end = a.findLastIndex((e) => e.type === 'native-step');
    assert.ok(end > 0 && a[end].done && a.some((e) => e.type === 'native-release'));
    // The final native step may emit its own effects after that step. Only
    // the cutoff's done/result fields and release disappear.
    a.length = end + 1;
    for (const k of ['done', 'result']) {
      delete a[end][k];
      delete b[end][k];
    }
    const changes = a.findIndex((e, j) => JSON.stringify(e) !== JSON.stringify(b[j]));
    assert.equal(changes, -1, 'changed prefix ' + index + ' event ' + changes);
    prefix = a.length;
    extension = later.result;
    assert.ok(extension.rounds <= limit && extension.rounds >= 24);
  }
  const step = play(c, 'step');
  if (!step.count)
    for (const [k, v] of Object.entries(step.result))
      assert.deepEqual(v, (extension ?? c)[k], 'untouched ' + index + ' ' + k);
  return { index, extension, prefix, step: step.result, moves: step.count };
}
const results = [];
const pending = rows
  .map((r, i) => i)
  .filter((i) => i % n === worker)
  .sort((a, b) => Number(rows[a].verified) - Number(rows[b].verified));
for (const i of pending) {
  try {
    results.push(replay(i));
  } catch (e) {
    console.error('record', i, rows[i].key, rows[i].seed);
    throw e;
  }
}
writeFileSync(resolve(root, 'worker-' + worker + '.json'), JSON.stringify(results), { flag: 'wx' });
