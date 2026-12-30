// The navigator receives observations, never a map, the true destination,
// a future route, or movement points. Unknown components cannot be inferred.
import assert from 'node:assert/strict';

const triple = (v) => Array.isArray(v) && v.length === 3 && v.every(Number.isSafeInteger);
const complete = (d) =>
  triple(d.direction) &&
  d.direction.every((x) => Math.abs(x) <= 1) &&
  d.direction.some(Boolean) &&
  Number.isSafeInteger(d.distance) &&
  d.distance > 0 &&
  d.distance % 5 === 0;
export function notebook(actor, { strict = false } = {}) {
  let start = null,
    stamp = null,
    anchor = null,
    fix = null,
    receipt = null;
  const log = [],
    lost = [],
    ids = new Set();
  let offset = [0, 0, 0],
    at = -1;
  function tick(t, id) {
    assert.ok(typeof id === 'string' && id && !ids.has(id) && Number.isSafeInteger(t) && t >= at);
    at = t;
    ids.add(id);
  }
  function lose(reason, id) {
    lost.push([reason, id]);
    offset = null;
  }
  return {
    begin({ owner, from, at: t, id, declared, retained }) {
      assert.ok(
        !start &&
          owner === actor &&
          typeof from === 'string' &&
          from &&
          [declared, retained].every((x) => typeof x === 'boolean'),
      );
      tick(t, id);
      start = { owner, from, at: t, id, declared, retained };
      if (!declared || !retained) lose(!declared ? 'not-planned' : 'no-faculties', id);
    },
    step(observation) {
      assert.deepEqual(Object.keys(observation).sort(), [
        'at',
        'direction',
        'distance',
        'evidence',
        'id',
        'kind',
        'owner',
      ]);
      const { owner, at: t, id, kind, evidence } = observation;
      assert.ok(start && !stamp && owner === actor && ['self', 'forced'].includes(kind));
      tick(t, id);
      const eligible = kind === 'forced' ? !strict && evidence === 'confirmed' : evidence === 'tracked';
      if (!complete(observation) || !eligible) {
        lose(kind === 'forced' && strict ? 'strict' : 'unknown', id);
      } else if (offset) {
        offset = offset.map((x, k) => x + observation.direction[k] * observation.distance);
      }
      log.push([
        t,
        id,
        kind,
        observation.direction?.slice() ?? null,
        observation.distance ?? null,
        evidence,
      ]);
    },
    remember(name) {
      assert.ok(start && !stamp && offset && name && log.length);
      anchor = { name, id: log.at(-1)[1], offset: offset.slice() };
    },
    returnTo({ owner, name, confirmed, at: t, id }) {
      assert.ok(start && !stamp && anchor && owner === actor && confirmed === true && name === anchor.name);
      tick(t, id);
      offset = anchor.offset.slice();
      fix = { name, at: t, id, source: anchor.id };
    },
    finish({ owner, at: t, id, place }) {
      assert.ok(
        start && !stamp && owner === actor && log.length && id === log.at(-1)[1] && t === at && place,
      );
      stamp = { place, at: t, id, bearing: offset?.slice() ?? null };
    },
    deliver({ owner, to, at: t, id, together, awake }) {
      assert.ok(start && !receipt && owner === actor && to !== owner && typeof to === 'string' && to);
      if (!together || !awake || !stamp || !stamp.bearing) return null;
      tick(t, id);
      receipt = { owner, to, at: t, id, source: stamp.id };
      return stamp.bearing.slice();
    },
    read: () => structuredClone({ start, strict, log, lost, anchor, fix, stamp, receipt }),
  };
}
