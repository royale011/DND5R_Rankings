// Referee-only diagnostic. Reuse the native draws through the agreed action.
// Afterwards, a window's i-th draw is shared only with that same window.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

export function future(seed, cut, sample, reference) {
  let active = false;
  let turn;
  let index;
  let original;
  const draws = {};
  const enter = (dice, round, id) => {
    turn = [round, id];
    index = 0;
    if (original) return;
    original = dice.uniform.bind(dice);
    dice.uniform = () => {
      if (!active) return original();
      const key = [...turn, index++].join('/');
      assert.ok(!Object.hasOwn(draws, key));
      const field = `4D/next/${seed}/${sample}/${key}`;
      const fresh = () => createHash('sha256').update(field).digest().readUInt32LE() / 2 ** 32;
      const value = sample === null ? original() : reference?.[key] ?? fresh();
      draws[key] = value;
      return value;
    };
  };
  return {
    enter,
    trigger(point) {
      if (point?.n === cut.n && point.t === cut.t && point.id === cut.id) {
        assert.ok(!active && point.post);
        active = true;
        index = 0;
      }
    },
    close() {
      assert.ok(active);
      return draws;
    },
  };
}
