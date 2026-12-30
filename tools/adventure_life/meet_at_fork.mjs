// A separate conditional plan, never an automatic score for leaving the wagon.
// Rebuild the live party once and follow the same contacts through handoff.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { gunzipSync, gzipSync } from "node:zlib";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { series } from "./after_post.mjs";
import { delivery } from "./dispatch.mjs";
import { link } from "./company.mjs";
const { H, shop, camp } = await link("wagon_rules");
const { face } = await link("outpost_gate");
const out = process.env.WATCH_WORK;
const mode = process.env.LIFE_FORK;
const sign = (q) =>
  createHash("sha256").update(JSON.stringify(q)).digest("hex");
const data = JSON.parse(
  readFileSync(
    resolve(process.env.W, "5etools-src/data/adventure/adventure-pabtso.json"),
  ),
);
const original = data.adventureData[0].data[1].entries[6].entries[6].entries;
assert.ok(
  original[2].includes("tie off the oxen") &&
    original[3].includes("five miles"),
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
const firstTime = -4 * H;
const pass = new Set([
  "back-with-report",
  "post-held",
  "tending",
  "out-of-sight",
  "survivors-out",
]);
// Each index denotes a different two-hour sentry. An off-duty block before
// the delayed sleeper starts or after an early sleeper wakes is not also
// claimed as part of that person's rest.
export function atCamp(count) {
  if (count === 4) return { begin: [0, 0, 0, 0], guard: [0, 1, 2, 3] };
  if (count === 3) return { begin: [0, 0, 1], guard: [2, 1, 2, 0, 0] };
  if (count === 2) return { begin: [0, 2], guard: [1, 1, 1, 0, 0, 0] };
  throw Error("unprotected stop");
}
function proofFor(dayStart, logs, opening, id) {
  let last = null;
  for (const [t, who, what, x] of opening.logs ?? []) {
    if (what === "Help" && x[0] === id && x[2]) last = t;
    if (what === "save" && who === id && x[5]) last = t;
    if (what === "healed" && x[0] === id) last = null;
  }
  for (const [rd, t, who, what, ...args] of logs) {
    if (what === "first-aid" && args[0] === id && args[2]) last = t;
    if (what === "death-check" && who === id && args[3]) last = t;
    if (what === "heal" && args[0] === id) last = null;
  }
  assert.ok(last !== null && last <= dayStart);
  return last;
}
export function resume(
  u,
  r,
  t,
  s,
  opening,
  result,
  crossing,
  ship,
  control,
  otherTeams = false,
) {
  assert.equal(sign(control), sign(result));
  const { clock } = u,
    steps = [],
    id = r.index;
  const current = () => clock.now - r.arrival;
  const advance = (to, event, ...data) => {
    assert.ok(Number.isSafeInteger(to) && to >= current());
    steps.push([current(), to, event, ...data]);
    clock.now = r.arrival + to;
  };
  const h = u.party.rests,
    start = current();
  const cargo = ship.actual;
  const mark = {
    key: result.key,
    parent: sign(result),
    start,
    mode: t.mode,
    priorReceipt: cargo?.stamp ?? null,
    known: t.known,
    alert: t.guardReport,
    post: result.stop,
    steps,
    eligible: false,
  };
  const all = u.persons.filter((w) => t.crew.includes(w.id));
  const active = all.filter((w) => !w.a.dead);
  const people = active.map((w) => w.id);
  const convoy = t.mode === "split";
  const driver = convoy ? u.persons.find((w) => w.id === t.driver) : null;
  const snapshots = () => u.persons.map(state);
  mark.before = snapshots();
  function finish(status) {
    return { ...mark, status, at: current(), after: snapshots() };
  }
  if (!pass.has(result.stop)) return finish("no-verified-return");
  const later = !convoy && !["regroup", "pursue"].includes(t.mode);
  if (
    later &&
    !(
      otherTeams &&
      ["out-of-sight", "back-with-report"].includes(result.stop) &&
      active.length === 4
    )
  )
    return finish("team-at-post");
  if (!active.length || !active.some((w) => w.a.hp > 0))
    return finish("no-escort");
  assert.equal(t.stop, "mouth");
  assert.equal(current(), result.at ?? s.at);
  if (convoy) {
    assert.ok(
      cargo.confirmed && cargo.signatures === 1 && cargo.driver === driver.id,
    );
    assert.ok(!all.includes(driver) && driver.a.hp > 0 && !driver.a.dead);
  } else if (later) {
    assert.equal(!!cargo, t.mode === "deliver");
  } else {
    assert.ok(
      !cargo &&
        t.memo.some((q) => q[1] === "tether" && q[2] === "original two oxen"),
    );
  }
  if (result.stop === "back-with-report") assert.equal(s.origin, "unseen");
  const behind = result.enteredExit && active.every((w) => w.out);
  const quiet =
    !!behind ||
    ["post-held", "tending", "back-with-report"].includes(result.stop);
  assert.ok(quiet);
  // The main record below is conditional on no fresh contact at a cleared
  // post or protected bend. The stricter no-wait record stops before waiting.
  const injured = active.filter((w) => w.a.hp === 0);
  if (injured.some((w) => !w.a.stable)) return finish("needs-first-aid");
  if (injured.length) {
    const watcher = active.find((w) => w.a.hp > 0);
    const wake = injured
      .map((w) => {
        const since = proofFor(start, result.history, opening, w.id);
        const hours = face(r.seed, 4, "1A-stable", w.id, since);
        return { w, since, hours, time: since + hours * H };
      })
      .sort((a, b) => a.time - b.time);
    for (const { w, since, hours, time } of wake) {
      assert.ok(w.a.stable && w.a.hp === 0 && time > start && watcher.a.hp > 0);
      advance(time, "stable-recovery", w.id, since, hours, watcher.id);
      w.a.hp = 1;
      w.a.failures = w.a.successes = 0;
      w.a.stable = false;
      w.prone = true;
    }
  }
  const prone = active.filter((w) => w.prone);
  if (prone.length) {
    advance(
      current() + 3,
      "stand",
      prone.map((w) => w.id),
    );
    for (const w of prone) w.prone = false;
  }
  for (const w of active)
    assert.ok(w.a.hp > 0 && !w.a.dead && !w.a.incapacitated);
  const back = behind ? Math.ceil((26400 - 5 * (24 - 18)) / 4.4) : 6000;
  // The two traps are already known. No assumed new equipping or restoration.
  assert.ok(t.mileage + back <= 8 * H);
  const mileage = t.mileage + back;
  mark.walked = mileage;
  advance(current() + back, "junction", people, back);
  for (const w of active) {
    w.dodge = w.shield = false;
    if (w.a.con === "Bless") w.a.con = "";
    w.a.rageOn = false;
    if (w.agathys) w.a.temp = 0;
    w.agathys = w.inspiration = w.flame = null;
  }
  const living = active.slice();
  const needsCamp =
    later ||
    convoy ||
    mileage + 4 * H > 8 * H ||
    shop(current() + 120 + 4 * H) !== current() + 120 + 4 * H;
  if (needsCamp) {
    if (living.length < 2) return finish("no-night-watch");
    const last = (id) => h.state(id).lastLongRestFinished;
    const lastRest = (w) =>
      last(w.id) === null ? firstTime : last(w.id) - r.arrival;
    const { begin, guard } = atCamp(living.length);
    const beginAt = camp(current(), Math.max(...living.map(lastRest)));
    const away = driver ? camp(cargo.finish, lastRest(driver)) : null;
    const schedules = living.map((w, i) => ({
      w,
      site: "junction",
      from: beginAt + begin[i] * 2 * H,
    }));
    if (driver) schedules.push({ w: driver, site: "village", from: away });
    const times = new Set();
    for (const e of schedules) {
      e.end = e.from + 8 * H;
      times.add(e.from);
      times.add(e.end);
    }
    if (driver) times.add(away + 12 * H);
    for (let k = 0; k < guard.length; k++) times.add(beginAt + k * 2 * H);
    assert.ok(
      !driver || away >= current(),
      "earlier village start requires interleaving",
    );
    clock.turn = null;
    for (const t0 of [...times].sort((a, b) => a - b)) {
      advance(t0, "camp-clock");
      for (const { w, end } of schedules)
        if (t0 === end) {
          const before = state(w);
          const rec = h.finish(w.id);
          assert.equal(rec.status, "finished");
          const done = h.apply(rec.recovery);
          assert.equal(done.status, "applied");
          assert.equal(done.event.kind, "long-rest");
          assert.equal(done.event.actorId, w.id);
          assert.ok(done.event.completed);
          assert.ok(w.a.hp === w.a.p.hp && w.a.hd === 1);
          assert.equal(w.h.ammo, before[5]);
          assert.deepEqual([...w.h.have], before[6]);
          if (t.mode !== "robbed" || t.town) w.h.ac = w.kit.baseAC;
          w.h.armorUntil = 0;
          advance(t0, "completed", w.id, before, state(w), done.event.id);
        }
      for (const { w, site, from } of schedules)
        if (t0 === from) {
          h.begin(w.id, "long", { site });
          advance(t0, "began", w.id, site);
        }
      const slot = (t0 - beginAt) / (2 * H);
      if (Number.isInteger(slot) && slot >= 0 && slot < guard.length) {
        const observer = living[guard[slot]];
        for (const { w, from, end, site } of schedules)
          if (site === "junction" && t0 >= from && t0 < end) {
            h.activity(w.id, w === observer ? "light" : "sleep");
          }
        advance(t0, "watch", observer.id, t0 + 2 * H);
      }
      if (driver && t0 === away + 8 * H) advance(t0, "driver-start", driver.id);
    }
    mark.camp = { first: beginAt, driver: away, night: guard.length * 2 * H };
    if (later) return finish("four-returned");
    if (driver) {
      assert.ok(
        current() === away + 12 * H &&
          current() >= beginAt + guard.length * 2 * H,
      );
      advance(current(), "reunion", driver.id, people);
      assert.ok(
        people.length + 1 === u.persons.filter((w) => !w.a.dead).length,
      );
      return finish(people.length === 3 ? "whole-reunion" : "survivor-reunion");
    }
  }
  assert.ok(!convoy && !cargo);
  advance(current() + 120, "untether", people);
  // Preserve each traveler's own identity. This assessment cannot also
  // assume that the same people immediately pressed on to rescue Sildar.
  const held = {
    where: "junction",
    at: current(),
    origin: r.arrival,
    walked: needsCamp ? 0 : mileage,
    tethered: true,
    oxen: 2,
    travellers: people,
  };
  if (shop(current() + 4 * H) !== current() + 4 * H)
    return finish("after-hours");
  const paid = delivery(u, crossing, ship.q, { recovered: held });
  assert.ok(
    paid.confirmed &&
      paid.signatures === 1 &&
      paid.team.length === people.length,
  );
  assert.equal(paid.arrival, held.at + 4 * H);
  assert.equal(paid.intake, paid.arrival);
  assert.deepEqual(paid.team, people);
  advance(paid.arrival, "town", people);
  advance(paid.finish, "signed", paid.stamp);
  mark.wagon = paid;
  return finish("returned-cargo");
}
export function outgoing(j, visit = null, otherTeams = false) {
  const original = JSON.parse(
    gunzipSync(readFileSync(resolve(out, "travel", mode, j + ".gz"))),
  );
  return series(j, (...args) => {
    const result = resume(...args, original[args[5].key[1]], otherTeams);
    return visit ? visit(result, ...args) : result;
  });
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, first, last] = process.argv.slice(2);
  for (let j = +first; j < +last; j++) {
    const done = outgoing(j);
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(done), { level: 1 }),
      { flag: "wx" },
    );
  }
}
