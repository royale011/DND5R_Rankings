// Only pass a listener the meaning they can actually recover. A code
// contains no coordinates, health bar, current route index or enemy list.
import assert from 'node:assert/strict';

export function meaning({
  heard,
  key = false,
  intercept = false,
  plain = false,
  sharedLanguage = false,
}) {
  if (!heard) return 'nothing';
  if (key || intercept || (plain && sharedLanguage)) return 'meet';
  return 'noise';
}

export function receipt(listener, heard, at, knowledge) {
  const content = meaning({ heard, ...knowledge });
  return { listener, at, content };
}

// An appointment may be known before the flight. Hearing a cry is not a
// fresh sighting. Losing contact only licenses a search of the agreed route.
export function response({ day, received, present, limit, joined, atMeeting, sawReturn, lastSeen }) {
  if (present || sawReturn) return joined ? 'go-home' : 'stand-down';
  const start = Math.min(limit, received === null ? Infinity : received + 6);
  if (day < start) return 'wait';
  if (lastSeen !== null) return 'assist';
  if (!atMeeting) return 'go-meet';
  return day < start + 6 ? 'keep-watch' : 'search';
}
export function notebook(origin, meeting) {
  const log = [];
  let offset = [0, 0, 0],
    shared = null;
  return {
    observe(actor, idx, t, token, a, b) {
      if (actor !== 'rogue' || shared || log.length >= origin - meeting) return;
      assert.ok(idx === log.length + 1 && (!log.length || log.at(-1)[1] <= t));
      const delta = b.map((v, j) => v - a[j]);
      assert.equal(Math.max(...delta.map(Math.abs)), 5);
      assert.ok(!log.some((row) => row[2] === token));
      log.push([idx, t, token, delta]);
      offset = offset.map((v, j) => v + delta[j]);
    },
    pass(at, id) {
      assert.ok(!shared && log.length === origin - meeting && log.at(-1)[1] < at);
      shared = { at, id, from: 'rogue', name: 'entrance', offset: offset.slice() };
      return structuredClone(shared);
    },
    read: () => structuredClone({ log, shared }),
  };
}
