import assert from 'node:assert/strict';
import test from 'node:test';
import { Foresight, message } from '../strength/adventure/lily_foresight.mjs';
import { reserve } from '../strength/adventure/lily_morning.mjs';
const use = (at = 1, id = '1') => ({ at, tag: 'T13', id, canSee: true, ready: true });
function find(kind, option, test) {
  for (let n = 1; n <= 5000; n++) {
    const c = new Foresight(n, kind, option);
    if (test(c, n)) return [c, n];
  }
  throw Error('no example');
}
test('Reports do not borrow a later die or accidentally tell the truth on a four', () => {
  for (let face = 1; face <= 20; face++)
    for (let roll = 1; roll <= 4; roll++)
      for (const mode of ['neutral', 'low', 'high', 'mirror']) {
        const pool = new Set();
        for (let other = 1; other <= 19; other++) {
          const placed = message(face, roll, mode, other);
          assert.equal(face === placed, roll !== 4);
          assert.ok(placed >= 1 && placed <= 20);
          pool.add(placed);
        }
        if (roll === 4 && mode === 'neutral') assert.equal(pool.size, 19);
      }
});
test('An unrevealed high result cannot trigger a replacement merely because it would succeed', () => {
  const [low, n] = find(
    'warlock',
    'guardLow',
    (c, seed) => c.stats.lies && new Foresight(seed, 'warlock', 'guardHigh').declare(use()) >= 15,
  );
  assert.equal(low.declare(use()), null);
  assert.equal(low.stats.exposed, 0);
  const preferred = new Foresight(n, 'warlock', 'guardHigh');
  const truth = preferred.declare(use());
  assert.equal(preferred.stats.exposed, 1);
  assert.deepEqual(preferred.known, [truth]);
  assert.equal(preferred.declare(use(2)), truth);
  assert.equal(preferred.stats.again, 1);
  preferred.failed('T13', '1', 2);
  assert.equal(preferred.declare(use(3)), null);
  assert.equal(preferred.declare(use(4, '2')), truth);
});
test('Visibility, consciousness, charge and the next rest are checked separately', () => {
  const [known, n] = find('warlock', 'once', (c) => !c.stats.lies && c.known[0] >= 15);
  assert.equal(known.declare({ ...use(), canSee: false }), null);
  assert.equal(known.declare({ ...use(1, '0'), ready: false }), null);
  assert.ok(known.declare({ ...use(1, '0'), canSee: false }) >= 15);
  assert.equal(known.declare(use(8)), null);
  known.rest('short', 3600);
  assert.equal(known.known.length, 1);
  assert.equal(known.stats.short, 1);
  assert.notEqual(n, 0);
  const [wiz] = find('wizard', 'normal', (q) => q.known.every((s) => s >= 15));
  assert.ok(wiz.declare(use(8)));
  assert.equal(wiz.declare(use(8)), null);
  wiz.rest('short', 3800);
  assert.equal(wiz.known.length, 1);
  assert.ok(wiz.declare(use(3900)));
  assert.equal(wiz.known.length, 0);
  wiz.rest('long', 90000);
  assert.equal(wiz.known.length, 2);
});
test('Advantage can preserve the other die without using the record twice', () => {
  const [plain, n] = find('warlock', 'guard', (c) => !c.stats.lies && c.known[0] >= 15);
  const full = new Foresight(n, 'warlock', 'guardWhole');
  const a = { id: '0', hp: 1 },
    other = { id: '1', hp: 1 };
  const session = { present: [a, other], now: 30 };
  for (const trial of [plain, full]) {
    const main = trial.read(session, 'T13', other);
    const next = trial.read(session, 'T13-help', other);
    assert.equal(next, trial === plain ? null : main);
    assert.equal(trial.stats.replaced, 1);
    assert.equal(trial.stats.advantage, 1);
  }
});
test('A low number can be kept for a visible strike. A short rest does not grant a choice of both rolls', () => {
  const [c] = find('warlock', 'guard', (t) => !t.stats.lies && t.known[0] <= 6);
  const old = c.known[0];
  assert.equal(c.declare(use()), null);
  assert.equal(c.declare({ ...use(2, 'sentry'), tag: 'claw' }), old);
  c.rest('short', 3600);
  assert.equal(c.known.length, 1);
  assert.equal(c.stats.records, 2);
  assert.equal(c.stats.claw, 1);
});
test('No second hour without a real window or an actual completed rest', () => {
  const state = (values) => {
    const session = {
      now: 0,
      actors: Array.from({ length: 4 }, () => ({ hp: 34 })),
      forecast: { known: values.slice() },
      pause() {
        if (this.forecast.known.length === 1) return false;
        this.now += 3600;
        this.forecast.known.shift();
        return true;
      },
    };
    return session;
  };
  for (const [plan, nums, n] of [
    ['guard', [9, 18], 0],
    ['middle', [7, 11, 17], 1],
    ['middle', [6, 19], 0],
    ['highOnly', [5, 8], 1],
    ['multiple', [7, 8, 9, 12, 16], 3],
    ['multiple', [7, 2, 19], 1],
    ['multiple', [8], 0],
    ['late', [6, 19], 1],
  ]) {
    const t = state(nums),
      out = {};
    assert.equal(reserve(t, out, plan), plan !== 'late');
    assert.equal(out.waits, n);
    assert.equal(t.now, n * 3600);
  }
});
