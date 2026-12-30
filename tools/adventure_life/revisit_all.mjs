// A deliberately equal opportunity control. Keep the first-visit branch
// and reopen only when the whole living party can actually return.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync, gunzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { outgoing } from "./meet_at_fork.mjs";
import { travel } from "./reenter.mjs";
const H = 3600;
const watch = process.env.WATCH_WORK;
const prior = (kind, j) =>
  JSON.parse(
    gunzipSync(
      readFileSync(resolve(watch, kind, process.env.LIFE_FORK, j + ".gz")),
    ),
  );
const state = (w) => [
  w.id,
  w.a.hp,
  w.a.dead,
  w.a.hd,
  w.a.slots.slice(),
  w.h.ammo,
  [...w.h.have],
  w.a.lay,
  w.a.wind,
  w.a.rages,
  w.a.inspire,
  w.a.temp,
];
export function afterTown(meet, u, r) {
  const actual = structuredClone(meet);
  const crew = u.persons;
  const h = u.party.rests;
  const confirm = actual.wagon;
  assert.ok(confirm.confirmed && confirm.team.length === 4);
  assert.equal(u.clock.now - r.arrival, confirm.finish);
  assert.deepEqual(actual.after, crew.map(state));
  const from = Math.max(
    u.clock.now,
    ...crew.map((w) => {
      const old = h.state(w.id).lastLongRestFinished;
      assert.ok(old !== null);
      return old + 16 * H;
    }),
  );
  u.clock.turn = null;
  u.clock.now = from;
  for (const w of crew) h.begin(w.id, "long", { site: "village" });
  u.clock.now += 8 * H;
  const events = [];
  for (const w of crew) {
    const before = state(w);
    const receipt = h.finish(w.id);
    assert.equal(receipt.status, "finished");
    const paid = h.apply(receipt.recovery);
    assert.ok(
      paid.status === "applied" &&
        paid.event.completed &&
        paid.event.actorId === w.id,
    );
    const after = state(w);
    assert.deepEqual(after.slice(5, 7), before.slice(5, 7));
    assert.equal(w.a.hp, w.a.p.hp);
    w.h.ac = w.kit.baseAC;
    w.h.armorUntil = 0;
    events.push([w.id, before, after, paid.event.id]);
  }
  actual.lodging = {
    from: from - r.arrival,
    to: u.clock.now - r.arrival,
    events,
  };
  u.clock.now += 4 * H;
  actual.at = u.clock.now - r.arrival;
  actual.after = crew.map(state);
  actual.status = "village-return";
  return actual;
}
export function anotherVisit(j) {
  const before = prior("return-one", j);
  const limited = prior("revisit", j);
  return outgoing(
    j,
    (meeting, u, r, t, eye, stamp, result) => {
      const i = meeting.key[1],
        old = before[i];
      let next = meeting;
      if (meeting.status !== "four-returned") assert.deepEqual(meeting, old);
      else {
        assert.equal(old.status, "team-at-post");
        assert.deepEqual(old.before, meeting.before);
      }
      if (
        meeting.status === "returned-cargo" &&
        meeting.wagon.team.length === 4 &&
        ["back-with-report", "out-of-sight"].includes(meeting.post)
      ) {
        next = afterTown(meeting, u, r);
      }
      const changed = meeting.status === "four-returned" || next !== meeting;
      if (!changed) return { key: old.key, same: true, stop: limited[i].stop };
      assert.equal(limited[i].stop, "no-full-meeting");
      assert.ok(
        next.status === "four-returned" || next.status === "village-return",
      );
      const visit = travel(next, next, u, r, t, eye, stamp, result);
      return {
        key: old.key,
        same: false,
        stop: visit.stop,
        meeting: next,
        visit,
      };
    },
    true,
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, lo, hi] = process.argv.slice(2);
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(anotherVisit(j)), { level: 1 }),
      { flag: "wx" },
    );
}
