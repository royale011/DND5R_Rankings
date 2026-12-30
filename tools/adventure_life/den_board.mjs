// Grid units are 5 feet. North of the stairs is the cave floor.
// This trial uses one declared stair and no unprinted side entrance.
import assert from "node:assert/strict";
import { lines } from "./den_lines.mjs";
export const at = (a, b) => a.every((x, i) => x === b[i]);
export function feet(rule, p, q, phase = 0) {
  const [x, y, z] = p.map((n, i) => Math.abs(n - q[i])).sort((a, b) => b - a);
  return (
    5 * (x + (rule === "alternating" ? Math.floor((y + (phase % 2)) / 2) : 0))
  );
}
const tag = (p) => p[0] + "," + p[1];
const built = new Map();
export function room(den, rule) {
  const version = JSON.stringify([rule, den.map, den.floor, den.entry]);
  if (built.has(version)) return built.get(version);
  assert.ok(["square", "alternating"].includes(rule));
  const area = [...den.floor, ...den.entry];
  const grid = new Map(area.map((p) => [tag(p), p]));
  assert.equal(grid.size, area.length);
  const neighbors = new Map();
  const step = (p, q) => {
    if (feet("square", p, q) !== 5) return false;
    if (p[2] !== q[2] && (p[0] !== 3 || q[0] !== 3)) return false;
    if (p[0] !== q[0] && p[1] !== q[1]) {
      if (!den.area && (p[0] >= 6 || q[0] >= 6)) return false;
      if (!grid.has(tag([p[0], q[1]])) || !grid.has(tag([q[0], p[1]])))
        return false;
    }
    return true;
  };
  for (const p of area)
    neighbors.set(
      tag(p),
      area.filter((q) => step(p, q)),
    );
  function adjacent(p, q) {
    return feet(rule, p, q) === 5 && step(p, q);
  }
  const sight = new Map();
  function visible(p, q) {
    if (at(p, q)) return true;
    const k = p + "-" + q;
    if (sight.has(k)) return sight.get(k);
    const n = 8 * Math.max(Math.abs(p[0] - q[0]), Math.abs(p[1] - q[1]));
    assert.ok(n);
    let seen = true;
    // From a point one square above the feet to the other actor's head.
    // A square exactly on the crest can be seen; a recessed upper
    // position may be hidden. Never borrow the enemy's vision.
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      const cell = grid.get(
        tag([
          Math.round(p[0] * (1 - t) + q[0] * t),
          Math.round(p[1] * (1 - t) + q[1] * t),
        ]),
      );
      if (!cell || cell[2] > p[2] * (1 - t) + q[2] * t + 1) {
        seen = false;
        break;
      }
    }
    sight.set(k, seen);
    sight.set(q + "-" + p, seen);
    return seen;
  }
  function walk({ start, remain, phase = 0, allies, enemy, forbidden, goal }) {
    const hold = new Set(allies.map(tag));
    const block = new Set(enemy.map(tag));
    const stop = new Set(forbidden.map(tag));
    const initial = { p: start, paid: 0, phase, path: [start] };
    const todo = [initial],
      reached = new Set();
    const found = [];
    while (todo.length) {
      todo.sort((a, b) => a.paid - b.paid);
      const v = todo.shift();
      const key = tag(v.p) + ":" + (v.phase % 2);
      if (reached.has(key)) continue;
      reached.add(key);
      if (!hold.has(tag(v.p))) found.push(v);
      for (const nxt of neighbors.get(tag(v.p))) {
        if (block.has(tag(nxt)) || stop.has(tag(nxt))) continue;
        const changes = nxt.reduce((n, k, i) => n + Number(v.p[i] !== k), 0);
        const paid = v.paid + feet(rule, v.p, nxt, v.phase);
        if (paid > remain) continue;
        todo.push({
          p: nxt,
          paid,
          phase: v.phase + Number(changes >= 2),
          path: [...v.path, nxt],
        });
      }
    }
    return found.sort((a, b) => goal(a.p) - goal(b.p) || a.paid - b.paid)[0];
  }
  const optics = lines(area);
  const board = {
    grid,
    adjacent,
    walk,
    visible: optics.visible,
    cover: optics.cover,
    canAim: optics.canAim,
    center: visible,
  };
  built.set(version, board);
  return board;
}
