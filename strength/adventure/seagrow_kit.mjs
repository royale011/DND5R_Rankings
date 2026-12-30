// All observations keep their original roles and seeds. Rebuild the reserve
// from the opening, only comparing cases that consumed the initial 20 arrows.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const root = resolve(process.argv[2]),
  worker = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { parents, paths, rows, previous } = JSON.parse(readFileSync(resolve(root, 'targets.json')));
const cache = {};
for (const [mode, data] of Object.entries({ original: parents, ...paths }))
  for (const [key, name] of Object.entries(data)) {
    const p = resolve(root, mode === 'original' ? '../limits' : '.', name, 'adventure/fungi.mjs');
    cache[mode + key] = await import(pathToFileURL(p));
  }
function play(c, mode) {
  const driver = cache[mode + c.key];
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
  const id = 'rogue';
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!r.coverage.testingOnly);
  const audit = t.session.audit();
  const arrows = audit.filter((e) => e.detail?.action === 'Shortbow');
  const limit = mode === 'spare' ? 40 : 20;
  for (const [j, e] of arrows.entries()) {
    assert.equal(e.detail.arrowsLeft, limit - j - 1);
    assert.equal(e.actorId, id);
  }
  const moves = audit.filter((e) => e.detail?.decision?.purpose === 'blade-approach');
  for (const e of moves) {
    assert.equal(e.detail.actorId, id);
    assert.ok(e.detail.observation.weapons.find((w) => w.name === 'Shortbow').ammunition.count === 0);
    assert.ok(e.detail.observation.items.some((i) => i.name === 'Rapier' && i.holder === id));
    assert.ok(e.detail.decision.cost <= e.detail.observation.movement + 1e-7);
    assert.ok(arrows.length === limit && audit.indexOf(e) > audit.indexOf(arrows.at(-1)));
  }
  if (mode === 'spare') {
    for (const item of ['extra-quiver', 'extra-arrows']) assert.equal(t.session.position(item).holder, id);
    assert.equal(
      r.loans.items.filter((i) => i.name === 'Arrows (20)').reduce((z, x) => z + x.quantity, 0),
      40
    );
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
    shots: arrows.length,
    advance: moves.length,
    melee: audit.filter((e) => e.detail?.action === 'Rapier').length,
    heat: audit.filter((e) => e.detail?.action === 'Heated Body').length,
    loan: r.loans.budgetCp,
  };
  if (r.giftAt !== null) {
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.onward.tarakAt, r.tarakAt);
  }
  const view = audit.findLast((e) => e.detail?.action === 'pc-decision')?.detail;
  const prefix =
    arrows.length < 20
      ? null
      : audit
          .slice(0, audit.indexOf(arrows[19]) + 1)
          .filter((e) => e.detail?.action)
          .map((e) => [
            e.at,
            e.detail.action,
            e.detail.actorId ?? e.actorId,
            e.detail.decision,
            e.detail.hit,
            e.detail.target,
            e.detail.damage,
          ]);
  return { result, view, prefix };
}
const results = [];
const indices = rows
  .map((r, i) => i)
  .filter((i) => i % n === worker)
  .sort((a, b) => Number(previous[a].step.verified) - Number(previous[b].step.verified));
for (const index of indices) {
  try {
    const c = rows[index],
      prior = previous[index].step;
    const a = play(c, 'blade');
    let dry = false;
    if (!prior.verified) {
      const before = play(c, 'original');
      for (const [k, v] of Object.entries(prior)) assert.deepEqual(before.result[k], v);
      const v = before.view.observation;
      assert.equal(v.actorId, 'rogue');
      assert.equal(before.view.decision.kind, 'wait');
      assert.equal(before.result.shots, 20);
      assert.equal(v.weapons.find((w) => w.name === 'Shortbow').ammunition.count, 0);
      assert.equal(v.items.find((x) => x.name === 'Rapier').holder, 'rogue');
      assert.deepEqual(before.prefix, a.prefix);
      dry = true;
    }
    if (!a.result.advance) for (const [k, v] of Object.entries(prior)) assert.deepEqual(a.result[k], v);
    let spare = null;
    if (a.result.shots === 20) {
      const b = play(c, 'spare');
      assert.deepEqual(a.prefix, b.prefix);
      assert.equal(b.result.loan - a.result.loan, 200);
      spare = b.result;
    }
    results.push({ index, dry, blade: a.result, spare });
  } catch (e) {
    console.error('case', index, rows[index].key, rows[index].seed);
    throw e;
  }
}
writeFileSync(resolve(root, 'worker-' + worker + '.json'), JSON.stringify(results), { flag: 'wx' });
