import assert from 'node:assert/strict';
import test from 'node:test';
import { chooseRefresh, RefreshWindow } from '../strength/adventure/refresh_window.mjs';
import { morning } from '../strength/adventure/lily_breach.mjs';

const facts = {
  source: 'short rest roll',
  renewsOnShort: true,
  ordinary: false,
  wantsNew: true,
  agreed: true,
  shelter: 'known refuge',
  safeUntil: 4200,
  departure: 'actual appointment',
  finishBy: 4650,
  left: 450,
};

test('A place to rest does not guarantee the remaining route will fit', () => {
  const decide = (changes) => chooseRefresh(600, false, { ...facts, ...changes });
  assert.equal(decide({}), 'request');
  assert.equal(decide({ finishBy: 4649 }), 'no-time');
  assert.equal(decide({ safeUntil: 4199 }), 'no-shelter');
  assert.equal(decide({ safeUntil: undefined }), 'no-shelter');
  assert.equal(decide({ finishBy: undefined }), 'no-time');
  assert.equal(decide({ finishBy: null, departure: null }), 'no-time');
  assert.equal(decide({ agreed: false }), 'no-agreement');
  assert.equal(decide({ ordinary: true }), 'use-existing-rest');
  assert.equal(decide({ renewsOnShort: false }), 'unproved-source');
  assert.equal(chooseRefresh(600, false, null), 'no-evidence');
});
test('An interruption uses elapsed time, not another refresh or new benefit', () => {
  const before = new RefreshWindow(false);
  const day = { now: 600, actors: [{ hp: 30 }] };
  const z = before.attempt(day, facts, (kind) => {
    assert.equal(kind, 'short');
    day.now += 360;
    return false;
  });
  assert.deepEqual(z, { reason: 'unfinished', seconds: 360, completed: false });
  const second = new RefreshWindow(before.asked);
  const b = second.attempt(
    day,
    { ...facts, source: 'a teammate', finishBy: null, safeUntil: 9000 },
    () => assert.fail(),
  );
  assert.equal(b.reason, 'already-asked');
  assert.equal(day.now, 960);
});
test('A fresh day is not a free reroll. Keep good or defensive rolls, charge one real hour for the middle', () => {
  for (const n of [1, 6, 7, 12, 14, 15, 20]) {
    const window = new RefreshWindow(false);
    const day = {
      now: 600,
      actors: [{ hp: 30 }, { hp: 32 }],
      forecast: { known: [n] },
      pause(kind) {
        assert.equal(kind, 'short');
        this.now += 3600;
        this.forecast.known = [10];
        return true;
      },
    };
    const result = morning(day, window, facts);
    const refresh = n >= 7 && n <= 14;
    assert.equal(result.completed, refresh);
    assert.equal(day.now, refresh ? 4200 : 600);
    if (refresh) assert.equal(morning(day, window, facts).reason, 'already-asked');
  }
});
test('Only an eligible group can request this group rest and a callback cannot confer a free hour', () => {
  const clock = { now: 600, actors: [{ hp: 20 }, { hp: 0 }] };
  const window = new RefreshWindow(false);
  assert.equal(window.attempt(clock, facts, () => assert.fail()).reason, 'ineligible');
  assert.equal(window.asked, false);
  clock.actors[1].hp = 1;
  assert.throws(() => window.attempt(clock, facts, () => true));
});
