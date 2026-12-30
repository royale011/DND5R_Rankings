import assert from "node:assert/strict";
import { room, feet } from "../tools/adventure_life/den_board.mjs";
import {
  kitFor,
  caughtOffGuard,
  inCover,
} from "../tools/adventure_life/lair_rules.mjs";

for (const rule of ["square", "alternating"]) {
  const p = [23, 11, 0],
    q = [22, 10, 0];
  const board = room(
    {
      area: "chief",
      map: "inside-corner",
      floor: [p, q, [22, 11, 0]],
      entry: [],
    },
    rule,
  );
  assert.equal(feet(rule, p, q), 5);
  assert.ok(board.visible(p, q));
  assert.equal(board.adjacent(p, q), false);
  const bear = { budget: 2 };
  assert.equal(kitFor(bear, false, 5, false, board.adjacent(p, q)), "Javelin");
  assert.equal(kitFor(bear, false, 5, false, true), "Morningstar");
  assert.equal(kitFor({ budget: 0 }, false, 5, false, false), null);
  assert.equal(kitFor(bear, true, 10, false, true), "Grab");
  assert.equal(kitFor(bear, true, 10, true, true), "Light Hammer");
  assert.equal(kitFor({ budget: 1 }, true, 15, false, false), null);
  assert.equal(kitFor(bear, true, 65, false, false), null);
  assert.equal(kitFor(bear, true, 15, false, false), "Light Hammer");
}
for (const n of [3, 4]) {
  const w = { a: { p: { mod: { Perception: n } } } };
  assert.equal(caughtOffGuard(true, w), n < 4);
  assert.equal(caughtOffGuard(false, w), false);
}
assert.ok(inCover([23, 12, 0], [24, 13, 0]));
assert.ok(!inCover([24, 13, 0], [25, 14, 0]));
assert.ok(!inCover([24, 13, 0], [23, 12, 0]));
