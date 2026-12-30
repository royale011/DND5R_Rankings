// An extra die on one roll must not advance the next attack. The first
// attempt retains its old stream. No target number, outcome or policy input.
import assert from 'node:assert/strict';
export function sequence() {
  const attempts = new Map();
  return (round, owner, actor, method, target) => {
    assert.ok(
      Number.isInteger(round) &&
        [owner, actor, method, target].every((x) => typeof x === 'string' && x.length),
    );
    const k = JSON.stringify([round, owner, actor, method]);
    const n = 1 + (attempts.get(k) ?? 0);
    attempts.set(k, n);
    return (category) =>
      n === 1 ? category : JSON.stringify(['repeat-v1', actor, method, n, target, category]);
  };
}
