import assert from "node:assert/strict";
import { corners } from "../tools/adventure_life/acid.mjs";
const pc = (id, x, y, z = 0) => ({ id, pos: [x, y, z] });
const source = pc("caster", 0, 0);
const enemies = [pc("one", 1, 0), pc("two", 2, 0), pc("three", 1, 1)];
for (const grid of ["square", "alternating"]) {
  const config = {
    grid,
    foes: enemies,
    source,
    initial: "one",
    protectedActors: [source],
  };
  const zone = corners(config);
  assert.equal(zone.footprint.length, 4);
  assert.deepEqual(zone.targets, ["one", "two", "three"]);
  assert.equal(zone.aim[0], 1.5);
  assert.deepEqual(
    corners({ ...config, foes: enemies.slice().reverse() }).aim,
    zone.aim,
  );
  const spare = corners({
    ...config,
    protectedActors: [source, pc("friend", 2, 1)],
  });
  assert.ok(spare && spare.targets.length < 3);
  const blocked = corners({ ...config, clear: () => false });
  assert.equal(blocked, null);
  assert.equal(corners({ ...config, foes: [pc("far", 14, 0)] }), null);
  const duplicate = corners({
    ...config,
    foes: [pc("soldier", 1, 0), pc("climber", 1, 0, 2)],
  });
  assert.equal(duplicate, null);
  const fromFeet = corners({
    ...config,
    unit: 5,
    foes: enemies.map((w) => ({ ...w, pos: w.pos.map((t) => t * 5) })),
  });
  assert.deepEqual(fromFeet.aim, zone.aim);
  assert.equal(
    corners({
      grid,
      source,
      initial: "one",
      foes: [pc("one", 1, 0)],
      protectedActors: [source, pc("other", 2, 0)],
    }),
    null,
  );
}
console.log(
  "Intersection, units, line, protected actors and safe alternatives verified.",
);
