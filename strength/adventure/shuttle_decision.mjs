// A shared clock does not imply a shared initiative list. The party sees
// group names in order, never rolls, modifiers, remaining actions or HP.
const groups = ['guard', 'second', 'pilot', 'guide', 'Sablewing', 'Darkmantles'];

export function chooseReturn(evidence) {
  if (!evidence || !['published', 'witnessed'].includes(evidence.source)) return 'hold';
  const list = evidence.sequence;
  if (!Array.isArray(list) || list.length !== groups.length || groups.some((id) => !list.includes(id)))
    return 'hold';
  const start = list.indexOf('guard') + 1;
  const next = list.concat(list).slice(start);
  return next.slice(0, next.indexOf('second')).some((x) => x === 'Sablewing' || x === 'Darkmantles')
    ? 'hold'
    : 'signal';
}

// Referee side of this particular test: an open list after the first full
// round, or no common record between the entrance and the room. No trace
// proves eyewitness coverage of both locations by the party on its own.
export function sharedList(table, scene, guard) {
  if (table !== 'published' || scene.round < 2) return null;
  const acted = new Set(scene.tape.map((x) => x[1]));
  if (!['Sablewing', 'mantle-0', 'mantle-1', 'mantle-2'].every((k) => acted.has(k))) return null;
  return {
    source: 'published',
    sequence: [...scene.order, guard]
      .sort((a, b) => b.total - a.total || a.index - b.index)
      .map((x) => x.role),
  };
}
