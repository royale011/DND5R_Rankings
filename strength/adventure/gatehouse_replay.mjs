import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const [directory, raw] = process.argv.slice(2);
const { openMountain, playMountain } = await import(pathToFileURL(resolve(directory, 'adventure/mountain.mjs')));
for (const { seed, choice, stage } of JSON.parse(raw)) {
  const pace = choice === 'ordinary' ? 'ordinary' : 'fast';
  const h = openMountain({
    seed,
    variant: 'card',
    pace,
    returnFixture: 'expedition',
    trail: { plan: 'outfitted' },
  });
  const r = playMountain(h, { until: 510 });
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!h.player.inCombat());
  const log = h.referee.registry.history;
  const sent = log.filter((x) => x.action === 'team-signal');
  const held = log.filter((x) => x.action === 'ally-blocks-door');
  const full = Object.keys(r.state.reached).length === 4;
  const clear = r.runState === 'all-four-withdrew';
  const dead = r.actors.filter((x) => x.dead).map((x) => x.id);
  assert.ok(
    !clear || (full && !dead.length && r.actors.every((x) => x.at === 'outside' && (x.hp > 0 || x.stable))),
  );
  const changed = sent.map((m) => {
    assert.ok(
      ['signal', 'adaptive', 'queue', 'selective'].includes(stage) &&
        m.clear &&
        m.speaker !== m.receiver &&
        m.separation <= 30 &&
        m.announced.length &&
        new Set(m.saw).size === 4 &&
        m.previous.includes(m.receiver) &&
        m.announced.every((k) => !m.previous.includes(k)),
    );
    for (const id of m.saw)
      assert.ok(r.state.observedArrivals[m.speaker].some((e) => e.subject === id && e.at <= m.at));
    for (const id of m.announced)
      assert.ok(
        r.state.observedArrivals[m.receiver].some(
          (e) =>
            e.subject === id && e.via === 'team-signal' && e.at === m.at && e.speaker === m.speaker && !e.point,
        ),
      );
    return [m.at, m.speaker, m.receiver, m.announced, m.separation];
  });
  const stopped = r.runState;
  const last = {};
  for (const x of log) {
    if (x.action === 'pc-decision')
      last[x.id] = [
        x.at,
        x.view.point,
        x.view.phase,
        x.view.knownArrivals.length,
        x.choice.main ?? null,
        x.choice.goal ?? null,
      ];
  }
  const figures = {
    seed,
    choice,
    stage,
    at: r.at,
    stopped,
    full,
    clear,
    dead,
    signals: changed,
    delayed: held.length,
    firstObstruction: held.length ? held[0] : null,
    hp: r.actors.map((x) => x.hp),
    positions: r.actors.map((x) => x.point),
    stable: r.actors.filter((x) => x.stable).map((x) => x.id),
    occupants: Object.keys(r.state.reached),
    status: stopped === 'observation-ended' && !dead.length ? last : null,
    gaps: r.state.material.map((x) => x.reason),
    prefix: createHash('sha256').update(JSON.stringify(log)).digest('hex'),
  };
  console.log(JSON.stringify(figures));
}
