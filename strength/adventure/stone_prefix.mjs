// Reproduce the original trajectory before enabling any continuation.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const [folder, original, raw] = process.argv.slice(2);
const load = (dir) => import(pathToFileURL(resolve(dir, 'adventure/mountain.mjs')));
const after = await load(folder),
  before = await load(original);
const hash = (src) => createHash('sha256').update(JSON.stringify(src)).digest('hex');
function entry(lib, seed) {
  const h = lib.openMountain({ seed, pace: 'ordinary', variant: 'card', returnFixture: 'expedition' });
  const r = lib.playMountain(h, { until: 510 });
  assert.deepEqual(h.session.assessment().executionFaults, []);
  assert.ok(!h.player.inCombat());
  const hist = h.referee.registry.history;
  const prefix = hist;
  const stable = {
    party: r.actors.map((a) => [
      a.id,
      a.point,
      a.hp,
      a.dead,
      a.stable,
      a.io.state.slots,
      a.io.state.hd,
      a.io.state.prepared,
    ]),
    npc: r.state.npcs.map((n) => [n.id, n.zone, n.hp, n.progress, n.ammunition]),
    door: r.state.door,
    bridge: r.state.ropes,
    stock: r.ammunitionStorage.remaining,
    known: r.state.reached,
  };
  return { r, prefix, stable };
}
for (const seed of JSON.parse(raw)) {
  const a = entry(before, seed),
    b = entry(after, seed);
  const regroup = b.r.runState === 'regroup-at-outer-edge';
  const equal = hash(a.stable) === hash(b.stable);
  const aligned = hash(b.prefix) === hash(a.prefix.slice(0, b.prefix.length));
  assert.ok(aligned && equal, 'difference before stop ' + seed);
  if (!regroup)
    assert.ok(a.r.runState === b.r.runState && a.r.at === b.r.at && a.prefix.length === b.prefix.length);
  const rest = a.prefix.slice(b.prefix.length);
  if (regroup)
    assert.ok(
      rest.every(
        (r) =>
          r.action === 'pc-decision' ||
          (['movement', 'reinforcement-march'].includes(r.action) && r.from === r.to),
      ),
      'active continuation',
    );
  console.log(
    JSON.stringify({
      seed,
      regroup,
      before: a.r.at,
      after: b.r.at,
      removed: rest.length,
      events: hash(b.prefix),
      state: hash(b.stable),
      hp: b.r.actors.map((a) => a.hp),
      dead: b.r.actors.filter((a) => a.dead).map((a) => a.id),
      stopped: b.r.runState,
      rankEligible: false,
    }),
  );
}
