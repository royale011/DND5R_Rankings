// Each instance belongs to one private referee. A player never receives the clock handle.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
const clocks = new WeakMap();
export function registerClock(owner, api) {
  assert(!clocks.has(owner));
  clocks.set(owner, api);
}

export const CYCLE = 12;
export function fit(now, stop) {
  assert(Number.isSafeInteger(now) && Number.isSafeInteger(stop) && now >= 0);
  return Math.max(0, Math.floor((stop - 1 - now) / CYCLE));
}
export const limit = (now, end, times) => {
  assert(Number.isSafeInteger(end) && end >= now && end < Number.MAX_SAFE_INTEGER);
  let stop = end + 1;
  for (const t of times) {
    if (!Number.isSafeInteger(t) || t <= now) return now;
    stop = Math.min(stop, t);
  }
  return stop;
};
function shifted(row, steps) {
  const offset = steps * 12,
    at = row.at + offset,
    round = row.boundary.round + 2 * steps;
  const id = (key) => 'e' + (Number(key.slice(1)) + 92 * steps);
  const event = { ...row, at, id: id(row.id), boundary: Object.freeze({ ...row.boundary, round }) };
  if (row.type === 'world') {
    Object.assign(event, {
      nativeStep: id(row.nativeStep),
      startedAt: at,
      due: at,
      detail: Object.freeze({ ...row.detail, at }),
    });
  }
  return Object.freeze(event);
}
function valid(movement, events) {
  if (movement.length !== 28 || events.length !== 92) return false;
  const wolves = new Map();
  let pos = 0;
  for (const row of events) {
    if (row.type === 'native-step') {
      if (row.done || row.payments.length || row.damageDecisions.length || row.result || row.operation)
        return false;
    } else if (row.type === 'world' && row.effects.length === 0 && row.adapterId === 'steading-source') {
      const r = row.detail;
      if (
        r.action !== 'movement' ||
        r.area !== 'yard' ||
        !/^u22-dire-wolf-\d\d$/.test(r.id) ||
        r.feet !== 4 ||
        r.cost !== 4 ||
        !same(r, movement[pos++])
      )
        return false;
      const prior = wolves.get(r.id);
      if (prior && (!same(prior.from, r.to) || !same(prior.to, r.from) || prior.at + 6 !== r.at))
        return false;
      wolves.set(r.id, r);
    } else return false;
  }
  return pos === 28 && wolves.size === 14;
}
function close(a, b) {
  return !!(
    a &&
    b &&
    a.until === b.until &&
    a.rolls === b.rolls &&
    b.now - a.now === 12 &&
    b.epoch - a.epoch === 2 &&
    b.records - a.records === 92 &&
    b.moves - a.moves === 28 &&
    same(a.shape, b.shape)
  );
}
// Probe two periods before using any template. Only whole pairs of rounds,
// and only strictly before the first known discontinuity, may be coalesced.
export function waiting(t, plan, advance, end, { cuts = [], shadow = false, verify = false } = {}) {
  const wall = clocks.get(t.session),
    p = t.player;
  const counts = { merged: 0, misses: 0, spans: [], events: 0, moves: 0 };
  assert(wall && Number.isSafeInteger(end) && end >= 4535 && end <= 9509 && p.now() === 4530);
  advance(4535);
  const observe = () => {
    const q = wall.peek();
    if (!q) return null;
    const now = p.now(),
      until = limit(now, end, [...q.stops, ...cuts.filter((v) => v > now)]);
    return { ...q, now, until, rolls: plan.rolls };
  };
  while (p.active() && p.now() < end) {
    const start = p.now();
    const a = observe();
    if (!a || fit(start, a.until) < 3) {
      // Normal execution also resolves a boundary at an exact tie.
      advance(Math.min(end, start + 12));
      counts.misses++;
      continue;
    }
    advance(start + 12);
    const b = observe();
    if (!close(a, b)) {
      counts.misses++;
      continue;
    }
    advance(start + 24);
    const c = observe();
    if (!close(b, c)) {
      counts.misses++;
      continue;
    }
    const last = wall.tail(),
      h = t.referee.registry.history.slice(-28);
    const cycle = last.slice(92);
    if (
      !valid(h, cycle) ||
      !same(
        last.slice(0, 92).map((e) => shifted(e, 1)),
        cycle,
      )
    ) {
      counts.misses++;
      continue;
    }
    const pairs = fit(c.now, c.until);
    if (!pairs) continue;
    const destination = c.now + CYCLE * pairs;
    // Re-evaluate the continuous time counter exactly, with original summation order.
    if (shadow) advance(destination);
    else wall.commit(destination, cycle, h, pairs);
    counts.merged += pairs * 2;
    counts.spans.push([c.now, destination, c.until, pairs, c.records, c.moves]);
    assert.equal(p.now(), destination);
    const z = wall.peek();
    assert(
      z &&
        same(z.shape, c.shape) &&
        z.epoch === c.epoch + pairs * 2 &&
        z.moves - c.moves === 28 * pairs &&
        z.records - c.records === 92 * pairs &&
        plan.rolls === c.rolls,
    );
    counts.events += z.records - c.records;
    counts.moves += z.moves - c.moves;
    if (verify) {
      const stamp = createHash('sha256')
        .update(
          JSON.stringify([z.shape, wall.details(), plan.active, plan.rolls], (_, v) =>
            v instanceof Set || v instanceof Map ? [...v] : v,
          ),
        )
        .digest('hex');
      counts.spans.at(-1).push(stamp, z.records - c.records, z.moves - c.moves);
    }
  }
  assert.equal(counts.events, counts.merged * 46);
  assert.equal(counts.moves, counts.merged * 14);
  return counts;
}

export function replayEvents(events, first, cycle, pairs) {
  let cursor = first;
  for (let i = 1; i <= pairs; i++)
    for (const old of cycle) {
      const item = shifted(old, i);
      assert.equal(item.id, 'e' + (cursor + 1));
      events[cursor++] = item;
    }
}
