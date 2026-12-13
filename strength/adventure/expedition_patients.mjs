// Read only at the last verified instant. No idle world, long rest or
// unopposed return to sleepers is presumed to pass between here and wake-up.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const [folder, raw] = process.argv.slice(2);
const { openMountain, playMountain } = await import(pathToFileURL(resolve(folder, 'adventure/mountain.mjs')));
for (const { seed, choice } of JSON.parse(raw)) {
  const h = openMountain({
    seed,
    pace: choice === 'ordinary' ? 'ordinary' : 'fast',
    variant: 'card',
    returnFixture: 'expedition',
    trail: { plan: 'outfitted' },
  });
  const r = playMountain(h, { until: 510 });
  const log = h.referee.registry.history;
  const prefix = createHash('sha256').update(JSON.stringify(log)).digest('hex');
  const helpers = r.actors
    .filter((x) => x.hp > 0 && !x.dead)
    .map((x) => h.player.view(x.id).observation.visible.local);
  const patients = r.actors
    .filter((x) => x.stable && !x.dead)
    .map((x) => {
      assert.equal(x.hp, 0);
      const schedule = log.findLast((q) => q.action === 'stable-recovery-scheduled' && q.id === x.id);
      assert.ok(schedule && schedule.due > r.at);
      const options = [];
      for (const v of helpers) {
        const target = v.allies.find((a) => a.id === x.id);
        if (!target.visible) continue;
        const touch = !!target.reachable;
        options.push({
          id: v.id,
          distance: target.distance,
          touch,
          word: v.spells.includes('Healing Word') && target.distance <= 60,
          cure: v.spells.includes('Cure Wounds') && touch,
          lift: touch && target.sameZone ? (target.loadMode ?? null) : null,
        });
      }
      return { id: x.id, zone: x.at, point: x.point, scheduled: schedule.due, options };
    });
  console.log(
    JSON.stringify({
      seed,
      choice,
      prefix,
      at: r.at,
      arrows: r.ammunitionStorage.remaining,
      clericSlots: r.actors[1].io.state.slots.slice(0, 2),
      door: r.state.door,
      roster: r.actors.map((x) => [x.id, x.at, x.point, x.hp, x.dead]),
      patients,
      able: helpers.map((x) => x.id),
      activeGuardZones: r.state.npcs.filter((n) => n.hp > 0).map((n) => n.zone),
    }),
  );
}
