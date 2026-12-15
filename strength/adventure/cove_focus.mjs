// At most one active investigator at each fixture. An investigator who
// checks a click can watch the room's one treasure lock for the next
// action. The investigator never receives the Guide's intended action.
export function decideWatch({ table, g, now, key, lastLook }) {
  if (table === 'posted') return g.id === 'assassin';
  return (
    table === 'working' &&
    key === 'pick' &&
    lastLook?.at === now &&
    lastLook.cue.key === 'pick' &&
    lastLook.cue.who === g.id
  );
}

export function stayedAtFixture({ cue, point, view, visible }) {
  if (!cue.aimed || !view || !visible) return false;
  const [x, y, z] = point;
  if (z !== 0) return false;
  // The actor, not the door he has just opened, must still be present.
  return cue.feature === 'west' ? x === 235 && y === 245 : x === 300 && y === 230;
}
