import assert from 'node:assert/strict';
import test from 'node:test';
import { focus, incoming, plan } from '../strength/adventure/lily_delay.mjs';

test('One receipt, movement before an attack and only one arrival', () => {
  for (const mode of ['square', 'alternating'])
    for (const gap of [15, 20, 25])
      for (const lag of [0, 1]) {
        const expected = plan(mode, lag, gap);
        assert.equal(expected.arrives, lag + 2);
        assert.equal(expected.guardDash, false);
        assert.equal(expected.hagDash, mode === 'alternating' || gap === 25);
        const a = [
          { tag: 'Morgan', hp: 82, order: lag ? 13 : 12 },
          { tag: 'kitchen', hp: 52, order: 13 },
          { tag: 'sentry', hp: 52, order: 13 },
        ];
        const wave = incoming(a, mode, gap);
        wave.phase(16, 1);
        assert.equal(a[0].hp, 0);
        assert.equal(wave.receipt().absent, 1);
        assert.equal(wave.move(a[1], 1), false);
        a[2].hp = a[1].hp = 0;
        assert.equal(wave.end(), false);
        wave.phase(17, expected.arrives);
        assert.equal(a[0].hp, 0);
        wave.phase(16, expected.arrives);
        assert.equal(a[0].hp, 82);
        assert.equal(wave.move(a[0], expected.arrives), expected.hagDash);
        a[0].hp = 12;
        wave.phase(16, expected.arrives + 1);
        assert.equal(wave.move(a[0], expected.arrives + 1), false);
        assert.equal(a[0].hp, 12);
        assert.equal(wave.end(), false);
        a[0].hp = 0;
        assert.equal(wave.end(), true);
        assert.equal(wave.receipt().entered, expected.arrives);
      }
});
test('A late entrant does not force a change of target', () => {
  const first = { tag: 'kitchen', hp: 41 },
    second = { tag: 'sentry', hp: 41 },
    later = { tag: 'Morgan', hp: 82 };
  const policy = focus('hold', (x) => ({ kitchen: 3, sentry: 2, Morgan: 1 })[x]);
  const active = [first, second];
  policy.choose(active, 1);
  assert.equal(active[0], second);
  policy.choose([later, first, second], 2);
  assert.deepEqual(policy.plan, [[1, 'sentry']]);
  policy.choose([later, first], 3);
  assert.deepEqual(policy.plan, [
    [1, 'sentry'],
    [3, 'Morgan'],
  ]);
  assert.throws(() => policy.choose([{ tag: 'departed', hp: 0 }], 4));
  const other = focus('kitchen', () => 0);
  const all = [later, second, first];
  other.choose(all, 1);
  assert.deepEqual(all, [first, later, second]);
});
