// Separate random streams for initiative windows. The actor retains the
// native Dice instance and draw order inside a window, including reactions.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

export function windows(seed, dice) {
  const used = new Set();
  return (round, id) => {
    const key = `4D/window/${seed}/${round}/${id}`;
    assert.ok(!used.has(key));
    used.add(key);
    const slot = createHash('sha256').update(key).digest().readUInt32LE();
    const fresh = new dice.constructor(slot);
    assert.ok(Number.isSafeInteger(fresh.x) && fresh.x > 0);
    dice.x = fresh.x;
    return slot;
  };
}
