// Re-establish the guide's cover on the already measured trail, before a new departure.
import assert from 'node:assert/strict';
import { way, hearing } from './treasury_track.mjs';
const bard = 'warlock',
  guide = 'rogue';
export function reset(s, seed) {
  const clock = s.session,
    start = clock.now,
    begin = clock.audit().length;
  const caster = s.party.actors.find((x) => x.id === bard).actor;
  const old = s.west.report().veil;
  const cast = (id, kind, to) => {
    let used = false;
    s.sceneTurn(id, (v) => {
      if (used) return;
      const action = v.attempts.find((x) => x.adapterId === kind && (!to || x.to === to));
      if (action) used = true;
      return action;
    });
    assert.ok(used, kind);
  };
  function move(path) {
    for (const site of path)
      for (const id of [bard, guide]) {
        cast(id, 'move', site);
        assert.equal(clock.position(id).at, site);
      }
  }
  move(way.slice(1));
  const voice = hearing(seed, way.at(-1), 'reset');
  assert.ok(!voice.heard);
  cast(bard, 'west-veil');
  const active = s.west.report().veil;
  assert.ok(active.token !== old.token && active.to === guide && caster.con === 'Invisibility');
  move(way.slice(0, -1).reverse());
  clock.advanceTo(Math.max(clock.now, ...[bard, guide].map((id) => clock.nextOwnTurnAt(id))));
  const log = clock.audit().slice(begin);
  const actions = log
    .filter((t) => t.type === 'completion' && [bard, guide].includes(t.actorId))
    .map((t) => [
      t.actorId,
      t.actionId,
      t.adapterId,
      t.startedAt,
      t.at,
      t.declaration.to ?? t.declaration.target,
    ]);
  const charges = log
    .filter((t) => t.type === 'payment')
    .map((t) => [
      t.actorId,
      t.actionId,
      t.at,
      t.accepted,
      t.before[t.actorId].state.slots,
      t.after[t.actorId].state.slots,
    ]);
  return { start, end: clock.now, actions, charges, voice, active };
}
