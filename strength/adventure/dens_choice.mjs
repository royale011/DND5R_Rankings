// A pre-agreed split when the other traveller is visibly free to return.
// This judgement does not know health totals, incoming hits or initiative.
import assert from 'node:assert/strict';
export function depart(policy, signal) {
  assert.ok(['stay', 'separate', 'confirmed'].includes(policy));
  assert.deepEqual(Object.keys(signal).sort(), ['free', 'standing', 'visible']);
  assert.ok(
    signal.visible
      ? [signal.standing, signal.free].every((v) => typeof v === 'boolean')
      : signal.standing === null && signal.free === null,
  );
  if (policy === 'confirmed') return signal.visible && signal.standing && signal.free;
  return policy === 'separate';
}
export function signal(b, mate, pilot) {
  if (!b.eyes(mate, pilot)) return { visible: false, standing: null, free: null };
  return { visible: true, standing: !!pilot.hp && !pilot.prone, free: b.attached(pilot).length === 0 };
}
