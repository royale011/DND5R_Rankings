// Standing order visible to every party before first contact. No score,
// downstream state, enemy intent, wake roll or deadline enters this choice.
import assert from 'node:assert/strict';

export function appoint(duty, original, recipient, available) {
  assert.ok(['fixed', 'relief', 'nearest'].includes(duty));
  return recipient === original || duty === 'nearest' || (duty === 'relief' && !available)
    ? recipient
    : original;
}

// Each potential recipient has an independent, nonexclusive custody witness.
// Only the authorised transfer can count. A second holder adds no points.
export function witnesses(people, crystals, sourceRef) {
  return {
    predicates: people.flatMap((recipient) =>
      crystals.map((entityId) => ({
        id: recipient + '/' + entityId,
        entityId,
        kind: 'delivery',
        recipient,
        sourceRef,
      })),
    ),
    objectives: people.map((id) => ({
      id,
      kind: 'all',
      predicates: crystals.map((k) => id + '/' + k),
      sourceRef,
    })),
  };
}

export function evidence(session) {
  return session
    .outcome()
    .filter((o) => o.value)
    .map((o) => {
      assert.ok(o.scorable && o.total === 4 && o.delivered.length === 4);
      return o.id;
    });
}

// A finite interruption-free observation, not a promise of a safe rest.
// Check every planned step. A watch expiring mid-action cannot finish it.
// A task deadline is separate: it never rewinds actual time or payments.
export const watches = Object.freeze({ field: 0, hour: 3600, four: 14400, clear: 14460 });
export function stopAt(start, condition) {
  assert.ok(Number.isSafeInteger(start) && start >= 0 && Object.hasOwn(watches, condition));
  return start + watches[condition];
}

// Express a one-step move using the shared variable-terrain leg schema.
export function legs({ records, terrain }) {
  assert.equal(records.length, terrain.length);
  return records.map(([turn, actor, from, to, prior, after, price, budget], i) => [
    turn,
    0,
    actor,
    from,
    to,
    prior,
    after,
    price,
    budget,
    [to],
    [price],
    [terrain[i]],
    null,
  ]);
}
