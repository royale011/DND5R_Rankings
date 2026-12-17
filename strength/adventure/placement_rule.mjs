// Placement is referee state. Only an actual inspection can reveal a loose item.
import assert from 'node:assert/strict';

function point(value) {
  assert.ok(Array.isArray(value) && value.length === 3 && value.every(Number.isFinite));
  return [...value];
}
export function locate({ cell, printed, variant }) {
  if (printed !== undefined) return { source: 'printed', target: point(printed) };
  if (cell === undefined) return { source: 'unresolved', target: null };
  const center = point(cell);
  if (variant === undefined) return { source: 'center', target: center };
  const offset = point(variant);
  assert.ok(offset.every(n => Math.abs(n) < 2.5));
  return { source: 'contrast', target: center.map((v,k) => v+offset[k]) };
}
export function witness(origin, target, segment) {
  if (!target) return null;
  const [x,y,z] = point(origin);
  for (const i of [-2.5,2.5]) for (const j of [-2.5,2.5]) {
    const from = [x+i,y+j,z];
    if (segment(from,target)) return from;
  }
  return null;
}
export function inspect({observer,location,known,lit,concealed,segment}) {
  if (!location.target) return { result:'unresolved' };
  if (concealed) return { result:'search' };
  const from = lit && witness(observer, location.target, segment);
  if (!from) return {result:'obscured'};
  return {result:known?'identified':'unknown',from};
}

// Deliberately no target coordinates, die, enemy state, phase number or score.
export function approach({canAct, sample, landmark, heap, remaining, distance, recent, peak, hp}) {
  if (!canAct || !sample || !landmark || !heap) return 'continue';
  if (recent > 0 || peak >= hp) return 'exposed';
  return remaining < distance ? 'try' : 'continue';
}
