// Fresh sessions, paired by entry strategy and original seed. The caller
// never passes a hidden test, a score or a desired roll to the controller.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const [directory, kind, raw] = process.argv.slice(2);
const file = (n) => pathToFileURL(resolve(directory, 'adventure', n));
const { openMountain, playMountain } = await import(file('mountain.mjs'));
const { plans } = await import(file('expedition_policy.mjs'));
const hash = (x) => createHash('sha256').update(JSON.stringify(x)).digest('hex');
if (kind === 'list') console.log(JSON.stringify(plans));
else
  for (const { seed, choice, plan } of JSON.parse(raw)) {
    assert.ok(['ordinary', 'react', 'hurry'].includes(choice));
    const h = openMountain({
      seed,
      variant: 'card',
      pace: choice === 'ordinary' ? 'ordinary' : 'fast',
      returnFixture: 'expedition',
      trail: { plan },
    });
    const r = playMountain(h, { until: 510 });
    assert.ok(!h.player.inCombat());
    assert.deepEqual(r.coverage.executionFaults, []);
    const state = h.referee.registry.history;
    const prefix = hash(state);
    if (kind === 'front') {
      const positions = r.actors.map((a) => a.point);
      const hp = r.actors.map((a) => a.hp);
      const dead = r.actors.filter((a) => a.dead).map((a) => a.id);
      const end = {
        seed,
        choice,
        prefix,
        positions,
        hp,
        dead,
        at: r.at,
        stop: r.runState,
        doors: r.state.door,
        guards: r.state.npcs.map((x) => [x.id, x.zone, x.hp]),
        bridge: r.state.ropes,
        gaps: r.coverage.material.map((x) => x.reason),
        entry: r.state.reached,
      };
      if (r.runState !== 'regroup-at-outer-edge') assert.throws(() => h.trail.run(), /no verified regroup/);
      console.log(JSON.stringify(end));
    } else {
      assert.ok(kind === 'journey' && plan in plans && r.runState === 'regroup-at-outer-edge');
      assert.throws(() => h.party.rests.begin('wizard', 'long'), /16 hours/);
      const row = h.trail.run();
      assert.throws(() => h.trail.run(), /no verified regroup/);
      for (const m of h.party.actors) {
        const seen = h.player.view(m.id).observation.visible.trail;
        assert.deepEqual(seen, { facts: ['smoke', 'shaft'] });
      }
      assert.ok(row.rankEligible === false && row.initial.every((p, i) => p.hp === r.actors[i].hp));
      console.log(JSON.stringify({ choice, prefix, ...row }));
    }
  }
