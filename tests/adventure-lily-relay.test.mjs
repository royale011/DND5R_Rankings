import assert from 'node:assert/strict';
import test from 'node:test';
import {
  report,
  eye,
  shared,
  sequence,
  windows,
  routes,
  legs,
} from '../strength/adventure/lily_relay.mjs';

test('Suspicion, a known signal, a detailed report and a current target are different facts', () => {
  const q = {
    at: 2,
    seen: true,
    arrived: true,
    acknowledged: true,
    common: false,
    code: false,
    observed: false,
    visibleNow: false,
  };
  assert.deepEqual(report(q), { at: 2, alarm: false, investigate: true, detail: false, current: false });
  const note = report({ ...q, code: true, observed: true });
  assert.ok(note.alarm && !note.detail && !note.current);
  for (const k of ['seen', 'arrived', 'acknowledged'])
    assert.equal(report({ ...q, code: true, [k]: false }).alarm, false);
  const contact = report({ ...q, common: true, observed: true });
  assert.ok(contact.detail && !contact.current);
  const link = { carried: true, samePlane: true, action: true, inSight: true };
  assert.ok(eye(link));
  for (const k of Object.keys(link)) assert.equal(eye({ ...link, [k]: false }), false);
});
test('The separated hag cannot cast from the shared pool; two disguises can consume both fifths', () => {
  const base = {
    ready: true,
    slots: [4, 3, 3, 3, 2, 1],
    spent: [0, 0, 0, 0, 2, 0],
    ranges: [30, 25, 30],
    spell: 'Dominate Person',
    sees: true,
    hears: true,
    understands: true,
    targetFeet: 60,
    charmable: true,
  };
  assert.deepEqual(shared(base), [6]);
  assert.deepEqual(shared({ ...base, spent: [0, 0, 0, 0, 2, 1] }), []);
  assert.deepEqual(shared({ ...base, spent: [0, 0, 0, 0, 1, 0] }), [5, 6]);
  for (const fail of [
    { ready: false },
    { sees: false },
    { charmable: false },
    { targetFeet: 65 },
    { ranges: [30, 35, 5] },
  ])
    assert.deepEqual(shared({ ...base, ...fail }), []);
  const say = { ...base, spell: 'Suggestion', targetFeet: 30 };
  assert.deepEqual(shared(say), [2, 3, 4, 6]);
  for (const fail of [{ hears: false }, { understands: false }, { targetFeet: 35 }])
    assert.deepEqual(shared({ ...say, ...fail }), []);
});
test('No action travels back in time or through an occupied bottleneck', () => {
  for (const stair of [20, 30, 40])
    for (const far of [true, false])
      for (const brisk of [true, false]) {
        const one = sequence(stair, far, brisk, 'solo');
        const lead = sequence(stair, far, brisk, 'reader');
        const partner = sequence(stair, far, brisk, 'partner');
        for (const q of [one, lead, partner]) {
          const roles = q.trace.filter((x) => ['identify', 'attempt'].includes(x[4]));
          assert.deepEqual(
            roles.map((x) => x[4]),
            ['identify', 'attempt'],
          );
          if (q !== lead) assert.ok(roles[1][0] > roles[0][0]);
        }
      }
  assert.equal(windows(6, 9, 3, 1).firstTries, 0);
  assert.equal(windows(6, 9, 3, 1).firstTie, 1);
  assert.equal(windows(6, 9, 3, 1).jointTries, 3);
});
test('Both approaches pass through the two T7 boundaries and charge interactions', () => {
  const { route, out, door } = legs(30, 30, true, true, true);
  assert.deepEqual(
    door.map((i) => route[i][1]),
    [110, 150],
  );
  assert.deepEqual(route.slice(0, out + 1).reverse(), route.slice(out, 2 * out + 1));
  const { square, alternating } = routes();
  assert.equal(square.length, 384);
  for (const wave of [square, alternating])
    for (const row of wave) {
      assert.equal(
        row.trace.reduce((n, a) => n + a[2], 0),
        row.closed ? 2 : 0,
      );
      for (const [, feet, opens] of row.trace)
        assert.ok(feet <= (row.fly ? 60 : 30) * (opens < 2 ? 2 : 1));
      assert.ok(row.firstTries <= row.jointTries);
    }
});
