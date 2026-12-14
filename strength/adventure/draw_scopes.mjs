// Referee-only. One context per native adventure lifetime. Nothing here
// depends on ranking, plan, class, grid, outcome, or opponent hit points.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const states = new WeakMap();

export function attach(day, card, aligned, noise) {
  assert.ok(!states.has(day) && typeof aligned === 'boolean' && typeof noise === 'boolean');
  assert.ok(Number.isSafeInteger(day.envSeed) && day.r && day.rd.length === 4);
  const state = {
    card,
    seed: day.envSeed,
    round: 0,
    seat: 'entry',
    phase: 'entry',
    aligned,
    noise,
    inserted: false,
    keys: new Map(),
    raw: new WeakMap(),
    sources: new WeakMap(),
    occurrences: new Map(),
  };
  states.set(day, state);
  for (const [i, d] of [day.r, ...day.rd].entries()) {
    assert.ok(!state.raw.has(d));
    state.raw.set(d, d.uniform.bind(d));
    state.sources.set(d, i);
    // Calls not yet labelled still belong to a particular initiative window
    // and world / PC stream. They are counted separately in the report.
    d.uniform = () => next(state, d, ['other']);
  }
}

function next(s, d, tag) {
  const pool = s.sources.get(d);
  assert.ok(pool !== undefined);
  const key = JSON.stringify([s.phase, s.round, s.seat, pool, ...tag]);
  if (!s.keys.has(key)) s.keys.set(key, []);
  const row = s.keys.get(key);
  let x;
  if (s.aligned && s.phase !== 'entry') {
    const data = JSON.stringify(['adventure/draw-v1', s.card, s.seed, key, row.length]);
    x = createHash('sha256').update(data).digest().readUInt32LE();
  } else x = s.raw.get(d)() * 4294967296;
  assert.ok(Number.isInteger(x) && x >= 0 && x < 4294967296);
  row.push(x);
  return x / 4294967296;
}

export function windowOf(day, phase, round, seat) {
  const s = states.get(day);
  assert.ok(s && typeof phase === 'string' && Number.isSafeInteger(round) && round >= 0);
  Object.assign(s, { phase, round, seat });
  if (phase === 'turn' && !s.inserted) {
    s.inserted = true;
    // Negative control. The additional random variate never enters the world,
    // clock, knowledge, actor, action list or any other resolution.
    if (s.noise) next(s, day.r, ['discard']);
  }
}

export function scoped(day, dice, ...parts) {
  const s = states.get(day);
  assert.ok(s && parts.length && parts.every((x) => typeof x === 'string' || Number.isSafeInteger(x)));
  const action = JSON.stringify([s.phase, s.round, s.seat, s.sources.get(dice), ...parts]);
  const n = s.occurrences.get(action) ?? 0;
  s.occurrences.set(action, n + 1);
  const view = Object.create(dice);
  view.uniform = () => next(s, dice, [...parts, n]);
  return view;
}

export function ledger(day) {
  const s = states.get(day);
  assert.ok(s?.inserted);
  return [...s.keys.entries()].map(([key, values]) => [JSON.parse(key), [...values]]);
}
