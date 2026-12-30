import assert from "node:assert/strict";
import { room, feet } from "../tools/adventure_life/den_board.mjs";
import { lines } from "../tools/adventure_life/den_lines.mjs";
const cells = [
  [0, 0, 0],
  [1, 0, 0],
  [2, 0, 0],
  [3, 0, 0],
  [4, 0, 0],
  [2, 1, 0],
  [3, 1, 0],
  [3, 2, 1],
  [3, 3, 2],
  [4, 3, 2],
];
const optics = lines(cells);
assert.equal(optics.visible(cells[0], cells[3]), true);
assert.equal(optics.visible(cells[0], cells.at(-1)), false);
assert.deepEqual(optics.cover(cells[0], cells[3], []), [0, 0]);
assert.deepEqual(optics.cover(cells[0], cells[3], [cells[1]]), [2, 2]);
assert.deepEqual(
  optics.cover(cells[0], cells[3], [cells[0], cells[3]]),
  [0, 0],
);
assert.throws(() => optics.cover(cells[0], cells.at(-1), []));
assert.equal(feet("square", [0, 0, 0], [2, 2, 0]), 10);
assert.equal(feet("alternating", [0, 0, 0], [2, 2, 0]), 15);
for (const rule of ["square", "alternating"]) {
  const local = room({ map: "test", floor: cells, entry: [] }, rule);
  assert.ok(local.adjacent(cells[6], cells[7]));
  assert.equal(local.adjacent(cells[5], cells[7]), false);
  const goal = (q) => feet(rule, q, cells[4]);
  const pass = local.walk({
    start: cells[0],
    remain: 10,
    allies: [cells[1]],
    enemy: [],
    forbidden: [],
    goal,
  });
  assert.deepEqual(pass.p, cells[2]);
  assert.equal(pass.paid, 10);
  const blocked = local.walk({
    start: cells[0],
    remain: 10,
    allies: [],
    enemy: [cells[1]],
    forbidden: [],
    goal,
  });
  assert.equal(blocked.paid, 0);
}
console.log("H6 geometry, cover, stairs and occupied spaces verified.");
