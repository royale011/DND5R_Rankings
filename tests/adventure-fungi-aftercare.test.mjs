import test from 'node:test';
import assert from 'node:assert/strict';
import { fallenTarget, recoveryClock } from '../strength/adventure/fungi_aftercare.mjs';

const prone = () => ({ hp: 0, stable: true, prone: true, dead: false });
const standLater = (a) => {
  a.hp = 1;
  a.stable = false;
};

test('choose a reachable target by sight and distance, not saves or future recovery', () => {
  const crew = [
    { i: 0, xy: [30, 5], down: true },
    { i: 3, xy: [5, 0], down: true },
    { i: 1, xy: [0, 5], down: true },
  ];
  for (const x of crew)
    for (const k of ['successes', 'hp', 'failures', 'stable', 'due', 'class', 'score'])
      Object.defineProperty(x, k, {
        get() {
          throw Error(k);
        },
      });
  assert.equal(fallenTarget([0, 0], crew).i, 1);
  assert.equal(fallenTarget([0, 0], crew.slice().reverse()).i, 1);
  assert.equal(fallenTarget([0, 0], [...crew, { i: 2, acting: true, xy: [100, 0] }]), null);
  assert.equal(fallenTarget([0, 0], []), null);
  assert.equal(fallenTarget([0, 0], [{ i: 0, down: false, xy: [20, 0] }]), null);
});

test('separate 1d4 clocks start at stabilization, including ties; waking leaves the actor prone', () => {
  const a = [prone(), prone(), { ...prone(), stable: false }, { ...prone(), dead: true }];
  const h = recoveryClock(a, (i) => [2, 1, 1][i]);
  assert.equal(h.observe(53).length, 2);
  assert.deepEqual(h.observe(64), []);
  assert.equal(h.next(), 3653);
  a[2].stable = true;
  h.observe(3653);
  assert.deepEqual(
    h.wake(3653, standLater).map((v) => v.i),
    [1]
  );
  assert.equal(h.next(), 7253);
  assert.equal(a[1].hp, 1);
  assert.ok(a[1].prone);
  assert.deepEqual(
    h.wake(7253, standLater).map((v) => v.i),
    [0, 2]
  );
  assert.equal(h.next(), Infinity);
  assert.ok(a[3].dead && a[3].hp === 0);
  assert.deepEqual(h.observe(7300), []);
});

test('damage cancels the old recovery; a later stabilization gets its own roll', () => {
  const a = prone(),
    cl = recoveryClock([a], (_, n) => n);
  cl.observe(40);
  const first = cl.ticket(0);
  a.stable = false;
  assert.equal(cl.observe(44)[0].type, 'cancel');
  assert.equal(cl.next(), Infinity);
  a.stable = true;
  cl.observe(72);
  assert.deepEqual(cl.wake(first.due, standLater), []);
  assert.equal(a.hp, 0);
  assert.equal(cl.ticket(0).episode, 2);
  assert.equal(cl.wake(7272, standLater).length, 1);
});

test('an actual heal or death removes the timer and a missed wake cannot be backdated', () => {
  const a = prone(),
    cl = recoveryClock([a], () => 4);
  cl.observe(18);
  standLater(a);
  cl.observe(22);
  assert.equal(cl.ticket(0), null);
  a.hp = 0;
  a.stable = true;
  cl.observe(200);
  assert.throws(() => cl.wake(14601, standLater), /skipped/);
  a.dead = true;
  cl.observe(14601);
  assert.deepEqual(cl.wake(14601, standLater), []);
  for (const x of [-1, 0, 1.5, 5]) assert.throws(() => recoveryClock([prone()], () => x).observe(8));
});
