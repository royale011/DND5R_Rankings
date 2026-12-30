import { pathToFileURL } from 'node:url';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const folder = resolve(process.argv[2]),
  batch = Number(process.argv[3]),
  total = Number(process.argv[4]);
const dirs = JSON.parse(readFileSync(folder + '/folders.json', 'utf8'));
const jobs = [];
for (const key of ['regular', 'translation']) {
  const { openFungi, playFungi } = await import(pathToFileURL(resolve(folder, dirs[key], 'adventure/fungi.mjs')));
  let ordinal = 0;
  for (const pursuit of ['active', 'hold'])
    for (const geometry of ['near', 'deep'])
      for (const policy of ['sweep', 'rush'])
        for (const armor of [true, false]) {
          for (let i = 0; i < 128; i++) {
            if (ordinal++ % total !== batch) continue;
            const seed = i < 64 ? 7051741 + i : 82013849 + i - 64;
            const end = 36 * 3600;
            const t = openFungi({
              observeUntil: end,
              level: 2,
              seed,
              geometry,
              policy,
              pursuit,
              blockage: 'book',
              gift: 'book',
            });
            const wizard = t.day.party[0],
              own = wizard.p;
            assert.equal(own.cls, 'Wizard');
            assert.equal(wizard.prepared.has('Magic Missile'), key === 'regular');
            assert.equal(wizard.prepared.has('Comprehend Languages'), key === 'translation');
            const r = playFungi(t, { armor, departure: 'stable' });
            const x = t.session.audit();
            assert.deepEqual(r.coverage.executionFaults, []);
            assert.ok(!r.coverage.testingOnly);
            const casts = x.filter((e) => e.actorId === 'wizard' && e.type === 'completion' && e.detail?.action);
            const missiles = casts.filter((e) => e.detail.action === 'Magic Missile');
            const damage = missiles.reduce((n, e) => n + e.detail.damage.amount, 0);
            const injured = t.day.party.map((m) => ({ hp: m.hp, dead: !!m.dead, stable: !!m.stable }));
            assert.ok(Number.isFinite(damage));
            if (r.survivorDelivery) {
              assert.ok(r.tarakAt !== null && r.battle.verifiedFinish && r.battle.active.length === 0);
              assert.equal(r.morel.holder, 'Tarak');
              for (const [j, name] of t.player.ids.entries()) {
                const here = t.session.position(name).at;
                assert.equal(here === 'dragons-rest', !injured[j].dead);
              }
            }
            const gaps = [...new Set(r.coverage.material.map((g) => g.reason))];
            assert.ok(key === 'regular' || missiles.length === 0);
            assert.ok(
              !r.coverage.routeVerified || (r.tarakAt !== null && r.battle.verifiedFinish && !gaps.length)
            );
            // Closing this observation never supplies an unperformed action.
            // Leave non-terminal rescue/retreat attempts open.
            let verified = null;
            if (r.survivorDelivery) {
              assert.equal(r.goals.supplies.points, 32.5);
              assert.equal(r.goals.midnight.points, 0);
              t.player.wait(end);
              const g = t.result().goals;
              assert.deepEqual(g.receipt, r.goals.receipt);
              assert.deepEqual(g.onward, r.goals.onward);
              assert.equal(g.assessment.parts[2].value, true);
              assert.equal(g.pressure.parts[2].value, false);
              assert.equal(g.assessment.parts[2].witness, g.receipt.witness);
              verified = { gift: g.assessment.value, midnight: g.pressure.value };
            }
            jobs.push({
              supply: {
                receipt: r.goals.receipt,
                points: r.goals.supplies.points,
                pressure: r.goals.midnight.points,
                onward: r.goals.onward,
                verified,
              },
              key,
              pursuit,
              geometry,
              policy,
              armor,
              seed,
              part: i < 64 ? 1 : 2,
              missiles: missiles.length,
              damage,
              ray: casts.filter((e) => e.detail.action === 'Ray of Frost').length,
              opened: r.openedAt,
              verified: r.battle.verifiedFinish,
              rounds: r.battle.rounds,
              received: r.giftAt,
              delivered: r.tarakAt,
              route: r.coverage.routeVerified,
              deliveredBySurvivors: r.survivorDelivery,
              recovery: r.recoveries,
              active: r.battle.active,
              gaps,
              hp: injured,
              candidateGaps: r.coverage.candidateGaps,
              at: r.at,
            });
          }
        }
}
writeFileSync(resolve(folder, 'shards', String(batch) + '.json'), JSON.stringify(jobs), { flag: 'wx' });
console.log(jobs.length);
