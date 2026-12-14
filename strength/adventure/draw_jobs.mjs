// One index per physical job. Extra dice within a check never renumber the
// next attempt. The leader, modifier and difficulty are not part of the draw.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

export function jobs(day, seed) {
  assert.ok(typeof day === 'string' && Number.isSafeInteger(seed));
  const counts = new Map();
  return (...parts) => {
    assert.ok(parts.length && parts.every((x) => typeof x === 'string' && x.length));
    const id = JSON.stringify(parts);
    const number = 1 + (counts.get(id) ?? 0);
    counts.set(id, number);
    let index = 0;
    return (sides) => {
      assert.ok(Number.isInteger(sides) && sides >= 2 && sides <= 65536);
      const ordinal = index++;
      for (let retry = 0; retry < 32; retry++) {
        const key = JSON.stringify(['day/check/v1', day, seed, parts, number, ordinal, retry]);
        const x = createHash('sha256').update(key).digest().readUInt32BE();
        if (x < 4294967296 - (4294967296 % sides)) return (x % sides) + 1;
      }
      throw Error('random source exhausted');
    };
  };
}
