// The room and objective are already reached for these conditional tests.
// Remembering a picture does not expose another room or a hidden door.
import assert from 'node:assert/strict';
export function likeness(value, observer, view) {
  if (view.room !== '11c' || !view.body || view.body === 'destroyed') return null;
  const mark = value[observer];
  if (!mark) return null;
  assert.ok(['51b', 'b72', 'name'].includes(mark));
  if (mark === 'name') return null;
  return {
    sense: 'sight',
    subject: 'slab-body',
    predicate: 'recognized',
    value: { person: 'Trobriand', source: mark },
  };
}

export function understood(facts) {
  const record = facts.find(
    (f) =>
      f.subject === 'slab-body' &&
      f.predicate === 'recognized' &&
      f.value?.person === 'Trobriand' &&
      ['51b', 'b72'].includes(f.value?.source),
  );
  if (!record) return null;
  return { id: record.id, source: record.value.source, from: record.provenance?.from ?? null };
}
