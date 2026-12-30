import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const [folder, day, raw] = process.argv.slice(2);
const load = (n) => import(pathToFileURL(resolve(folder, n + '.mjs')));
const digest = (v) => createHash('sha256').update(JSON.stringify(v)).digest('hex');
const state = (h) =>
  h.party.actors.map(({ id, identity, actor: a }) => [
    id,
    identity,
    a.hp,
    !!a.dead,
    !!a.stable,
    a.failures,
    a.successes,
    [...a.slots],
  ]);
const start = (h) => ({ team: state(h), prepared: h.party.actors.map((m) => [...m.actor.prepared].sort()) });
const act = (e, tag) => e.action === tag;

async function town(q) {
  const { openGiants, playGiants } = await load('adventure/giants');
  const grid = await load('adventure/aftermath_distance');
  grid.reset();
  const h = openGiants({ seed: q.seed, riderRules: 'continue' });
  const begin = start(h);
  const r = playGiants(h, { until: q.until });
  assert.deepEqual(r.coverage.executionFaults, []);
  const log = h.referee.registry.history;
  const roster = h.party.actors.map((m) => m.id);
  const paths = log.filter((e) => act(e, 'movement-budget') && e.path.length);
  const moves = paths.map((x) => [
    x.round,
    x.turn,
    x.id,
    x.from,
    x.to,
    x.prior,
    x.carry,
    x.cost,
    x.budget,
    x.path,
    x.stepCosts,
    x.terrain,
    x.passenger,
  ]);
  const events = log.filter(
    (e) =>
      [
        'cover-assessed',
        'movement-budget-stop',
        'escape-step',
        'no-escape-step',
        'escape-blocked',
        'forced-overlap',
        'Healing Word',
        'Spare the Dying',
        'Cure Wounds',
        'aid-check',
        'aid-set-down',
        'aid-lift',
      ].includes(e.action) ||
      (act(e, 'damage') && roster.includes(e.id) && e.before.hp > 0 && e.after.hp === 0) ||
      act(e, 'death-save'),
  );
  const last = r.state.pcs.map((t) => [t.id, ...t.point, t.zone]);
  const npcs = r.state.npcs;
  const moved = npcs.filter((x) => x.group === 'north' || x.group === 'south' || x.id.startsWith('civil-'));
  assert.equal(moved.length, 8);
  const arriving = moved.map((x) => [x.id, x.arrived, x.zone, x.hp, x.dead]);
  const choiceEvents = log.filter((e) => act(e, 'pc-decision'));
  const orders = choiceEvents.map((e) => [
    e.round,
    e.id,
    e.choice.main ?? null,
    e.choice.bonus?.name ?? null,
    e.choice.goal?.[1] === -250,
  ]);
  const fees = h.session
    .audit()
    .filter((e) => e.type === 'native-step' && e.payments?.length)
    .map((e) => [e.at, e.boundary.index, e.payments.map((x) => [x.actorId, x.spell, x.rank])]);
  const remaining = npcs.filter((x) => x.team === 'raiders' && !x.dead && !x.departed).map((x) => x.id);
  const casualties = log.filter(
    (e) => act(e, 'damage') && roster.includes(e.id) && e.before.hp > 0 && e.after.hp === 0,
  );
  return {
    begin,
    end: state(h),
    stop: r.state.stopReason,
    now: r.at,
    round: r.state.round,
    loc: last,
    alive: remaining,
    fragment: r.state.fragment.phase,
    escaped: r.state.fragment.escapedAt,
    received: r.state.evidence?.at ?? null,
    arriving,
    events,
    paid: fees,
    orders,
    down: casualties.map((e) => [e.at, e.id]),
    gap: r.coverage.material.map((x) => x.reason),
    finished: r.coverage.localResolved,
    geo: { moves, ranges: grid.counts() },
    tape: digest(log),
  };
}
async function run(q) {
  if (day === '2A') return town(q);
  return (
    await import(
      new URL(day === '4A' ? './aftermath_crown_probe.mjs' : './aftermath_shop_probe.mjs', import.meta.url)
    )
  ).observe(q, { load, digest, state, start });
}
for (const { where, ...input } of JSON.parse(raw)) {
  const observation = await run(input);
  const bytes = JSON.stringify({
    input,
    observation,
    edition: folder.split('/').at(-1),
    rankEligible: false,
  });
  writeFileSync(where, gzipSync(bytes, { level: 3 }), { flag: 'wx' });
  console.log(JSON.stringify([input.seed, digest(observation)]));
}
