// Each plan starts with its own from-scratch replay. No serialization of
// actors, no replacement roll, and no second session at the campsite.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const [folder, raw] = process.argv.slice(2);
const load = (file) => import(pathToFileURL(resolve(folder, 'adventure', file)));
const { openMountain, playMountain } = await load('mountain.mjs');
const { plans } = await load('stone_tooth.mjs');
const requests = JSON.parse(raw);
if (!requests.length) console.log(JSON.stringify(Object.keys(plans)));
for (const { seed, plan } of requests) {
  const t = openMountain({
    seed,
    trail: { plan },
    pace: 'ordinary',
    variant: 'card',
    returnFixture: 'expedition',
  });
  const r = playMountain(t, { until: 510 });
  assert.equal(r.runState, 'regroup-at-outer-edge');
  assert.equal(r.objectives.entrance.met, null);
  assert.equal(t.trail.started(), false);
  assert.throws(() =>
    t.session.quotes('wizard', { adapterId: 'trail-fall', target: 'wizard', opportunityId: 'invented' }),
  );
  assert.throws(() => t.party.rests.begin('wizard', 'long'), /16 hours/);
  const row = t.trail.run();
  assert.throws(() => t.trail.run(), /no verified regroup/);
  for (const m of t.party.actors) {
    const seen = t.player.view(m.id).observation.visible.trail;
    assert.deepEqual(seen.facts, [...(plan === 'noLead' ? [] : ['smoke']), ...(row.found ? ['shaft'] : [])]);
    assert.deepEqual(Object.keys(seen), ['facts']);
  }
  assert.equal(t.referee.stock.arrows, r.ammunitionStorage.remaining);
  console.log(JSON.stringify(row));
}
