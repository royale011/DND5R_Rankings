import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const [path, raw] = process.argv.slice(2);
const { openStormCove, playCove } = await import(pathToFileURL(resolve(path, 'storm_cove.mjs')));
const q = JSON.parse(raw);
const game = openStormCove(q.world);
const receipt = playCove(game, { ...q.policy, finish: false, install: false });
assert.deepEqual([receipt.at, receipt.nightAt], [61748, 61200]);
assert.equal(receipt.cardAssessment.parts[1].value, null);
assert.equal(game.session.canDeliver(), true);
for (const forbidden of ['journey', 'short-rest', 'cast:Dimension Door', 'take']) {
  assert.ok(!game.view('rogue').attempts.some((e) => e.adapterId === forbidden));
  assert.throws(() => game.session.quotes('rogue', { adapterId: forbidden, to: 'cove' }));
}
game.sceneTurn('rogue', (v) =>
  v.observation.visible.at === 'vane'
    ? null
    : (v.attempts.find((x) => x.adapterId === 'move' && x.to === 'vane') ??
      v.attempts.find((x) => x.adapterId === 'dash')),
);
game.sceneTurn('rogue', (v) => v.attempts.find((x) => x.adapterId === 'install'));
const complete = game.finish();
assert.equal(complete.cardAssessment.parts[1].value, true);
assert.equal(complete.pressure.parts[1].value, false);
assert.equal(game.session.canDeliver(), false);
assert.deepEqual(game.session.assessment().executionFaults, []);
assert.ok(game.session.audit().filter((e) => e.type === 'deadline').length === 1);
