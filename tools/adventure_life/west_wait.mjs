import assert from "node:assert/strict";
import { link } from "./company.mjs";
const { face } = await link("outpost_gate");
function health(w) {
  const a = w.a;
  return [
    a.hp,
    a.hd,
    a.slots.slice(),
    a.rages,
    a.wind,
    a.lay,
    a.inspire,
    a.temp,
    a.con,
    w.h.ammo,
    [...w.h.have],
    a.used.has("recovery"),
  ];
}
// Only when the caller has covered the actual H2 contact and the turnoff
// remains safe. No one may decide from a future attack, die or destination.
export function respite(u, r, at, proof, inside = false) {
  const den = inside === "den";
  const group = u.persons;
  assert.equal(group.length, 4);
  const need = group.filter(
    (w) => w.a.hp * 2 <= w.a.p.hp && w.a.hd > 0 && w.a.hp + 2 < w.a.p.hp,
  );
  if (!need.length) return null;
  assert.ok(
    (den
      ? proof?.accepted === true &&
        proof.captive === "bound" &&
        proof.at === at() &&
        proof.supported === true
      : inside
        ? proof?.reason === "awake-at-cover" &&
          proof.carry?.clear < proof.at &&
          proof.at === at() &&
          proof.status.length === 4 &&
          proof.wait > 0
        : proof && proof.every((e) => !e[1])) &&
      group.every((w) => w.a.hp > 0 && !w.a.dead),
  );
  const approach = group.map((w) => [
    w.id,
    w.a.p.speed,
    inside ? 0 : 6 * Math.ceil(120 / w.a.p.speed),
  ]);
  const seconds = Math.max(...approach.map((x) => x[2]));
  const start = at();
  const record = {
    need: need.map((w) => w.id),
    start,
    approach,
    seconds,
    payments: [],
  };
  const rests = u.party.rests;
  u.clock.turn = null;
  u.clock.now += seconds;
  for (const w of group) {
    w.a.con = "";
    w.a.rageOn = false;
    w.a.roadBookPresent = w.h.held("Spellbook");
    rests.begin(w.id, "short");
  }
  record.since = at();
  u.clock.now += 3600;
  for (const w of group) {
    const a = w.a,
      known = health(w),
      draws = [];
    const prior = u.day.r.die;
    const paid = rests.finish(w.id);
    assert.equal(paid.status, "finished");
    let recovered;
    u.day.r.die = (n) => {
      assert.equal(n, a.p.hitDieFaces);
      const score = face(
        r.seed,
        n,
        den ? "H6-shelter" : inside ? "H4-shelter" : "H2-shelter",
        w.id,
        draws.length,
      );
      draws.push(score);
      return score;
    };
    try {
      recovered = rests.apply(paid.recovery);
    } finally {
      u.day.r.die = prior;
    }
    assert.equal(recovered.status, "applied");
    assert.equal(recovered.event.actorId, w.id);
    assert.ok(
      recovered.event.completed && recovered.event.kind === "short-rest",
    );
    assert.equal(known[1] - a.hd, draws.length);
    assert.equal(draws.length, Number(known[1] > 0 && known[0] + 2 < a.p.hp));
    assert.equal(
      a.hp,
      Math.min(
        a.p.hp,
        known[0] + draws.reduce((t, v) => t + Math.max(1, v + a.p.stat[2]), 0),
      ),
    );
    if (w.cls === "Wizard" && (!a.roadBookPresent || known[11]))
      assert.deepEqual(a.slots, known[2]);
    // The first encounter's one-hour temporary armor and ten-minute effects
    // have expired by the time of return. Keep paid eight-hour armor if active.
    a.temp = 0;
    w.agathys = w.flame = w.inspiration = w.bless = null;
    if (w.h.armorUntil && u.clock.now >= w.h.armorUntil) w.h.ac = w.kit.baseAC;
    const after = health(w);
    assert.deepEqual(known.slice(9, 11), after.slice(9, 11));
    record.payments.push([
      w.id,
      a.p.hitDieFaces,
      a.p.stat[2],
      known,
      draws,
      after,
      recovered.event.id,
    ]);
  }
  u.clock.now += seconds;
  record.end = at();
  return record;
}
