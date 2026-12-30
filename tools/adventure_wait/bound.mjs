// Exhaust the supported integer horizons. A tie belongs to the ordinary interpreter.
import assert from 'node:assert/strict';
import { fit, limit, registerClock, waiting, replayEvents } from './idle.mjs';
import { encodeRun, decodeRun } from './wire.mjs';
for (let gap = 1; gap <= 9509 - 4530 + 1; gap++) {
  const now = 4530,
    stop = now + gap;
  let n = 0;
  while (now + 12 * (n + 1) < stop) n++;
  assert.equal(fit(now, stop), n);
  assert.equal(fit(now, limit(now, 9509, [stop, 20000])), n);
}
for (const t of [0, 4530, 4530.25, NaN, Infinity, null, undefined]) {
  assert.equal(limit(4530, 9509, [t]), 4530);
}
assert.equal(fit(9023, 9035), 0);
assert.equal(fit(9022, 9035), 1);
assert.equal(limit(4530, 9509, []), 9510);
assert.equal(limit(4530, 9509, [9029, 5010, 5010, 9023]), 5010);
assert.throws(() => fit(4.25, 6));
assert.throws(() => fit(0, Infinity));
assert.throws(() => limit(5, 4, []));
// An ordinary time counter cannot stand in for a trusted lane.
const session = {},
  player = { now: () => now, active: () => true };
let now = 4530;
registerClock(session, { peek: () => null, commit: () => assert.fail('no lane') });
assert.throws(() => registerClock(session, {}));
const trace = [];
const out = waiting(
  { session, player },
  {},
  (s) => {
    trace.push(s);
    now = s;
  },
  4579,
);
assert.equal(now, 4579);
assert.equal(out.merged, 0);
assert.deepEqual(trace, [4535, 4547, 4559, 4571, 4579]);
assert.throws(() => waiting({ session: {}, player }, {}, () => {}, 4590));
const template = Array.from({ length: 92 }, (_, n) => ({
  at: 4600 + Math.floor(n / 46) * 6,
  id: 'e' + (n + 1),
  type: 'native-step',
  boundary: { round: 1 + Math.floor(n / 46) },
}));
const rows = [...template];
replayEvents(rows, 92, template, 3);
assert.equal(rows.length, 368);
assert.equal(rows.at(-1).boundary.round, 8);
assert.equal(rows.at(-1).id, 'e368');
assert.equal(rows[92].at, 4612);
assert.ok(Object.isFrozen(rows[92]) && Object.isFrozen(rows[92].boundary));
assert.equal(
  JSON.stringify(decodeRun(encodeRun(rows, [[0, 0, 0, 3, 92]]), replayEvents)),
  JSON.stringify(rows),
);
assert.throws(() => encodeRun(rows, [[0, 0, 0, 4, 92]]));
assert.throws(() => encodeRun(rows, [[0, 0, 0, 3, 2]]));
assert.throws(() => decodeRun(JSON.stringify([[[], 3]]), replayEvents));
assert.throws(() => decodeRun(JSON.stringify([[template, 999]]), replayEvents));
assert.throws(() => replayEvents([], 0, template, 1));
console.log('clock, missed guard, 4980 cutoffs and lossless indexing OK');
