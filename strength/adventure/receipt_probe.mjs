import assert from 'node:assert/strict';
import { observe as field } from './receipt_field.mjs';
export async function observe(q, env) {
  // Follow the same paid path. Decisions in the hall cannot inspect the
  // length of a control or choose which replay to score.
  const { later, ...combat } = await field(q, env);
  if (later === null) return { ...combat, watches: [] };
  const watches = [later];
  for (const [condition, crossing, watch] of [
    ['hour', q.crossing, q.watch],
    ['four', q.crossing, q.watch],
    ['clear', q.crossing, q.watch],
    ...(q.duty === 'fixed'
      ? [
          ['clear', true, 'accept'],
          ['clear', true, 'refuse'],
        ]
      : []),
  ]) {
    const { later: next, ...prefix } = await field({ ...q, condition, crossing, watch }, env);
    assert.deepEqual(prefix, combat);
    assert.ok(next);
    watches.push(next);
  }
  return { ...combat, watches };
}
