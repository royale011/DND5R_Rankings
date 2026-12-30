import assert from "node:assert/strict";
import { eligible, priority } from "../tools/adventure_life/road_medicine.mjs";
const patient = { ko: 100, a: { dead: false, hp: 1, incapacitated: true } };
assert.ok(eligible(patient));
for (const diff of [
  { dead: true },
  { hp: 0 },
  { hp: 4 },
  { incapacitated: false },
])
  assert.ok(!eligible({ ...patient, a: { ...patient.a, ...diff } }));
assert.ok(!eligible({ ...patient, ko: 0 }));
const patients = [
  { id: "B", cost: 0 },
  { id: "C", cost: 5 },
];
function trial(policy, order, options = patients) {
  return priority({
    actors: order,
    who: "A",
    opponents: ["enemy"],
    patients: options,
    policy,
  }).map((k) => k.id);
}
for (const list of [patients, [...patients].reverse()]) {
  assert.deepEqual(trial("next", ["C", "enemy", "B", "A"], list), ["C"]);
  assert.deepEqual(trial("next", ["B", "A", "enemy", "C"], list), []);
  assert.deepEqual(trial("nearby", ["B", "A", "enemy", "C"], list), ["B"]);
  assert.deepEqual(trial("reach", ["C", "enemy", "B", "A"], list), ["C", "B"]);
}
