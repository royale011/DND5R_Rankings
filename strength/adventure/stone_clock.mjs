// Referee-only projection after a genuine withdrawal. This is a roster of
// assignments, not a second combat engine or a clock visible to the party.
import assert from 'node:assert/strict';

export const HOUR = 3600;
export const PATROLS = Object.freeze([47.5 * HOUR, 119.5 * HOUR]);

export function garrison(state, departedAt) {
  assert.equal(state.stopReason, 'regroup-at-outer-edge');
  assert.ok(state.door.barred && state.ropes.length === 2);
  const roster = new Map(state.npcs.map((x) => [x.id, { id: x.id, hp: x.hp, station: x.zone }]));
  assert.equal(roster.size, state.npcs.length);
  const alive = (id) => roster.get(id)?.hp > 0;
  const service = (prefix) => [1, 2, 3, 4].map((i) => prefix + i).filter(alive);
  const moves = [];
  const stationed = (id, to, ref) => {
    assert.ok(alive(id));
    const actor = roster.get(id);
    moves.push({ at: departedAt, id, from: actor.station, to, ref });
    actor.station = to;
  };
  // Areas 2 and 11 describe the same two people. Neither post creates
  // duplicates of the original archer casualties or of Burdug from area 9.
  if (alive('Great Ulfe')) {
    for (const id of service('reserve11-').slice(0, 2)) stationed(id, 'west-door', '2+11');
    const vacant = state.npcs.filter((n) => n.id.startsWith('archer-') && n.hp <= 0);
    for (const [i, id] of service('reserve14-').slice(0, vacant.length).entries()) {
      stationed(id, vacant[i].zone, '4+14');
    }
    assert.ok(!roster.has('Burdug'));
    moves.push({ at: departedAt, id: 'Burdug', from: '9', to: 'archer-support', ref: '2+4+9' });
    roster.set('Burdug', { id: 'Burdug', hp: null, station: 'archer-support' });
  }
  const broken = state.ropes.every((h) => h === 0),
    by = departedAt + 72 * HOUR;
  const passed = [];
  function admit(group, at) {
    assert.ok(group === passed.length && PATROLS[group] === at);
    const room = group === 0 ? 'room14' : 'cave5';
    const ids = Array.from({ length: 4 }, (_, i) => 'patrol-' + (group + 1) + '-' + (i + 1));
    for (const id of ids) {
      assert.ok(!roster.has(id));
      roster.set(id, { id, hp: null, station: room });
    }
    passed.push({ at, room, ids });
  }
  function summary(at) {
    assert.ok(at >= departedAt);
    const present = [...roster.values()].filter((n) => n.hp !== 0);
    return {
      at,
      patrols: passed.length,
      byStation: present.reduce((r, n) => {
        r[n.station] = (r[n.station] ?? 0) + 1;
        return r;
      }, {}),
      bridge: !broken ? 'see-existing-damage' : at < by ? 'repair-time-unknown' : 'repaired-by-now',
    };
  }
  return { admit, summary, moves, passed, repairBy: broken ? by : null };
}

// Probes stop at first possible contact. A near camp never receives a free
// night of recovery or an assumed win against the returning group.
export function campContact(distance, quiet) {
  assert.ok(Number.isFinite(distance) && distance >= 0 && typeof quiet === 'boolean');
  return quiet ? distance < 90 : distance <= 180;
}
