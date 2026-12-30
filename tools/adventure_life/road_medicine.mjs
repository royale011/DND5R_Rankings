// A trial for the 2024 *melee knockout* only. A dying target at
// zero HP cannot be woken with this action.
import assert from "node:assert/strict";

export function eligible(patient) {
  return (
    !!patient.ko &&
    !patient.a.dead &&
    patient.a.hp === 1 &&
    !!patient.a.incapacitated
  );
}
// The caller supplies the public cyclic order of known actors and
// currently active opponents. No initiative number or future roll is read.
export function priority({ actors, who, opponents, patients, policy }) {
  assert.ok(["next", "nearby", "reach"].includes(policy));
  assert.ok(
    actors.length &&
      new Set(actors).size === actors.length &&
      actors.includes(who),
  );
  assert.ok(opponents.length && new Set(opponents).size === opponents.length);
  assert.ok(
    new Set(patients.map((p) => p.id)).size === patients.length &&
      patients.every(
        (p) =>
          Number.isSafeInteger(p.cost) &&
          p.cost >= 0 &&
          !opponents.includes(p.id),
      ),
  );
  const turn = actors.indexOf(who);
  const until = (k) => {
    const i = actors.indexOf(k);
    assert.ok(turn >= 0 && i >= 0 && i !== turn);
    return (i - turn + actors.length) % actors.length;
  };
  const next = Math.min(...opponents.map(until));
  return patients
    .filter((x) =>
      policy === "nearby" ? !x.cost : policy === "reach" || until(x.id) < next,
    )
    .map((x) => ({ ...x, offset: until(x.id), first: until(x.id) < next }))
    .sort(
      (a, b) =>
        Number(b.first) - Number(a.first) ||
        a.offset - b.offset ||
        a.cost - b.cost,
    );
}
