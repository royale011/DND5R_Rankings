import assert from 'node:assert/strict';
import test from 'node:test';
import { complete, earlyEnd } from '../strength/adventure/knockout_period.mjs';
import { RestAuthority } from '../strength/adventure/rest.mjs';

function sample(hd, spend) {
  const t = { hp: 1, hd, dead: false, now: 10, ward: 0, rev: 0 };
  const authority = new RestAuthority({
    clock: () => t.now,
    actors: [{ id: 'A', lastLongRestFinished: null }],
    health: () => t,
    revision: () => t.rev,
    recover() {
      if (spend && t.hd) {
        t.hd--;
        t.hp += 4;
      }
      t.rev++;
      t.ward++;
      return { ok: true, evidence: { spent: hd - t.hd, gained: t.hp - 1 } };
    },
  });
  authority.begin('A', 'short', { activity: 'sleep' });
  return { t, authority, wake: (start = 10) => complete(authority, 'A', start, () => t) };
}
test('Completing the right physical period ends a KO even at one HP; spending a die remains optional', () => {
  for (const [hd, spend] of [
    [0, true],
    [1, false],
    [1, true],
  ]) {
    const { t, wake } = sample(hd, spend);
    t.now += 3599;
    assert.equal(wake(), null);
    t.now++;
    assert.equal(wake(11), null);
    const v = wake();
    assert.equal(v.reason, hd && spend ? 'regained-hit-points' : 'completed-knockout-rest');
    assert.equal(v.gain, hd && spend ? 4 : 0);
    assert.equal(v.spent, hd && spend ? 1 : 0);
    assert.equal(t.ward, 1);
    assert.equal(wake(), null);
    assert.equal(t.ward, 1);
  }
});
test('An interrupted rest, a different rest or zero HP cannot use that receipt', () => {
  for (const reason of ['initiative', 'damage', 'spell']) {
    const { t, authority, wake } = sample(0, false);
    t.now += 120;
    authority.interrupt('A', {
      kind: reason,
      damage: 1,
      spellLevel: 1,
      sourceRef: 'recorded interruption',
    });
    t.now += 3600;
    assert.equal(wake(), null);
    assert.equal(t.ward, 0);
  }
  const a = sample(1, true);
  a.t.now += 3600;
  a.t.hp = 0;
  assert.equal(a.wake(), null);
  assert.equal(a.t.ward, 0);
});
test('Healing must actually restore HP. Early first aid requires a paid action and DC 10. Other causes remain.', () => {
  const now = { hp: 1, dead: false };
  assert.equal(earlyEnd(now), null);
  assert.equal(earlyEnd({ ...now, hp: 3, restored: 2 }), 'regained-hit-points');
  const check = { paid: true, reached: true, total: 9 };
  assert.equal(earlyEnd({ ...now, medicine: check }), null);
  check.total = 10;
  assert.equal(earlyEnd({ ...now, medicine: check }), 'first-aid');
  assert.equal(earlyEnd({ ...now, hp: 0, medicine: check }), null);
  assert.throws(() => earlyEnd({ ...now, medicine: { ...check, paid: false } }));
});
