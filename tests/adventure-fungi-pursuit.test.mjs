import test from 'node:test';
import assert from 'node:assert/strict';
import { detour } from '../strength/adventure/fungi_pursuit.mjs';

test('way around a fallen PC spends actual feet in the open cave', () => {
  for (const room of [35, 65])
    for (const speed of [20, 30]) {
      const start = [room, 0],
        target = [0, 0],
        fallen = [room - 5, 0];
      const route = detour(start, target, [fallen, target], speed, 5);
      assert.ok(route);
      const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
      assert.ok(distance(route.via, target) > distance(start, target));
      assert.ok(distance(route.to, target) < distance(start, target));
      assert.ok(route.feet > distance(route.to, start));
      assert.ok(Math.abs(route.feet - distance(route.via, start) - distance(route.via, route.to)) < 1e-7);
      assert.ok(route.feet <= speed);
      for (const [a, b] of [
        [start, route.via],
        [route.via, route.to],
      ]) {
        for (let i = 0; i <= 40; i++) {
          const point = a.map((x, j) => x + ((b[j] - x) * i) / 40);
          assert.ok(distance(point, fallen) >= 5 - 1e-7 && distance(point, target) >= 5 - 1e-7);
        }
      }
    }
});

test('two blocked flanks or insufficient movement do not grant a free detour', () => {
  const start = [35, 0],
    target = [0, 0],
    blocked = [[30, 0], target, [35, -5], [35, 5]];
  assert.equal(detour(start, target, blocked, 30, 5), null);
  assert.equal(detour(start, target, [target], 5, 5), null);
  assert.equal(detour([5, 0], target, [target], 30, 5), null);
});
