// Verify that permitting a lateral move has no effect before one is taken.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const root = resolve(process.argv[2]),
  worker = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { paths, rows, previous, indices } = JSON.parse(readFileSync(resolve(root, 'targets.json')));
const cache = {};
for (const [mode, data] of Object.entries(paths))
  for (const [key, name] of Object.entries(data))
    cache[mode + key] = await import(pathToFileURL(resolve(root, name, 'adventure/fungi.mjs')));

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
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!r.coverage.testingOnly);
  const audit = t.session.audit(),
    moves = audit.filter((e) => e.detail?.via);
  const arrows = audit.filter((e) => e.detail?.action === 'Shortbow');
  const qty = mode === 'spare' ? 40 : 20;
  arrows.forEach((e, i) => assert.equal(e.detail.arrowsLeft, qty - 1 - i));
  const gap = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  for (const { detail: d } of moves) {
    assert.equal(pursuit, 'active');
    assert.equal(d.action, 'movement');
    const cost = gap(d.from, d.via) + gap(d.via, d.to);
    assert.ok(Math.abs(cost - d.feet) < 1e-7 && cost <= d.limit + 1e-7);
    assert.ok(cost > gap(d.from, d.to) + 1e-7);
  }
  if (r.giftAt !== null) {
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.onward.tarakAt, r.tarakAt);
    assert.equal(r.goals.midnight.points, 0);
  }
  const decisions = audit
    .filter((e) => e.detail?.action)
    .map((e) => [
      e.at,
      e.detail.action,
      e.detail.actorId ?? e.actorId,
      e.detail.decision,
      e.detail.hit,
      e.detail.target,
      e.detail.damage,
      e.detail.via,
      e.detail.to,
    ]);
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
    loan: r.loans.budgetCp,
    turns: moves.length,
    first: moves[0]?.at ?? null,
    snakes: moves.filter((e) => e.detail.actorId === 'fire-snake').length,
  };
  return { result, decisions };
}
const result = [];
for (let i = worker; i < indices.length; i += n) {
  const index = indices[i],
    c = rows[index],
    prior = previous[index];
  const a = play(c, 'blade');
  if (!a.result.turns)
    for (const [k, v] of Object.entries(a.result))
      if (k in prior.blade) assert.deepEqual(v, prior.blade[k], index + ' ' + k);
  let spare = null;
  if (prior.spare || a.result.shots === 20) {
    const b = play(c, 'spare');
    const cut = a.decisions.findIndex(
      (_, j) =>
        a.decisions[j][1] === 'Shortbow' &&
        a.decisions.slice(0, j + 1).filter((z) => z[1] === 'Shortbow').length === 20
    );
    if (cut < 0) {
      assert.deepEqual(a.decisions, b.decisions);
      assert.deepEqual({ ...a.result, loan: b.result.loan }, b.result);
    } else assert.deepEqual(a.decisions.slice(0, cut + 1), b.decisions.slice(0, cut + 1));
    assert.equal(b.result.loan - a.result.loan, 200);
    spare = b.result;
  }
  result.push({ index, blade: a.result, spare });
}
writeFileSync(resolve(root, 'worker-' + worker + '.json'), JSON.stringify(result), { flag: 'wx' });
