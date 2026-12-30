// Reload actual first and second visits. Stop where the party is missing
// or the return has not been proved. No choice is made from the outcome.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync, gunzipSync } from "node:zlib";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { outgoing } from "./meet_at_fork.mjs";
import { afterTown } from "./revisit_all.mjs";
import { travel } from "./reenter.mjs";
import { respite } from "./west_wait.mjs";
import { board } from "./approach.mjs";
import { link } from "./company.mjs";
const { face } = await link("outpost_gate");
const { begin, register } = await link("well_dice");
const { during } = await link("field_picker");
const hash = (obj) =>
  createHash("sha256").update(JSON.stringify(obj)).digest("hex");
const branch = process.env.LIFE_FORK;
const load = (name, j) =>
  JSON.parse(
    gunzipSync(
      readFileSync(resolve(process.env.WATCH_WORK, name, branch, j + ".gz")),
    ),
  );
const turned = (p) => p.id;
export const assets = (w) => ({
  id: w.id,
  job: w.a.p.cls,
  point: w.pos,
  slots: w.a.slots.slice(),
  hp: w.a.hp,
  max: w.a.p.hp,
  dead: w.a.dead,
  stable: w.a.stable,
  armor: w.h.ac,
  armorUntil: w.h.armorUntil,
  hd: w.a.hd,
  wind: w.a.wind,
  lay: w.a.lay,
  rages: w.a.rages,
  inspire: w.a.inspire,
  temp: w.a.temp,
  con: w.a.con,
  gear: [...w.h.have],
  ammo: w.h.ammo,
});
const clear = new Set(["post-held", "tending"]);
const clockCap = 3 * 24 * 3600;
const meta = JSON.parse(
  readFileSync(resolve(process.env.W, "5etools-src/data/items.json")),
).item;
const packs = meta
  .filter((x) => x.source === "XPHB" && x.name.endsWith("'s Pack"))
  .map((q) => [q.name, q.entries.join(" ")]);
export function lighting(u, ids, at, wet = null) {
  const options = [];
  for (const w of u.persons) {
    const { m, h, a, id } = w;
    if (!a.hp || a.dead || !ids.includes(id)) continue;
    const holders = [...h.have].filter((t) => t[1] > 0);
    for (const src of m.sourceInventory)
      if (
        src.resource === "Light" &&
        holders.length &&
        src.families?.includes("cantrip") &&
        src.basis === "class-cantrip"
      ) {
        const req = {
          actorId: id,
          claim: {
            grantId: src.grantId,
            spell: "Light",
            route: "cantrip",
            rank: 0,
          },
        };
        const state = m.io.snapshot(),
          quote = m.io.enumerate(req, state)[0];
        if (!quote) continue;
        const equip =
          holders.find((e) => e[0] === "Amulet") ??
          holders.find((e) => e[0].endsWith(" Pack")) ??
          (w.h.town ? holders[0] : undefined);
        if (equip)
          options.push({
            w,
            method: "Light",
            carried: equip[0],
            seconds: 3600,
            bright: 20,
            dim: 40,
            cast: { req, state, quote },
          });
      }
    if (
      w.h.town &&
      w.h.held("Torch") &&
      w.h.held("Tinderbox") &&
      !wet?.has(id) &&
      (w.spentLight?.get("Torch") ?? 0) < w.h.have.get("Torch")
    )
      options.push({
        w,
        method: "Torch",
        carried: "Torch",
        stock: w.h.have.get("Torch"),
        seconds: 3600,
        bright: 20,
        dim: 40,
      });
    for (const [name, text] of packs) {
      if (wet?.has(id) || !h.held(name) || !text.includes("Tinderbox"))
        continue;
      if (text.includes("10 {@item Torch"))
        options.push({
          w,
          method: "Torch",
          carried: name,
          stock: 10,
          seconds: 3600,
          bright: 20,
          dim: 40,
        });
      if (
        text.includes("Hooded Lantern") &&
        text.includes("7 flasks of {@item Oil")
      )
        options.push({
          w,
          method: "Hooded Lantern",
          carried: name,
          stock: 7,
          seconds: 21600,
          bright: 30,
          dim: 60,
        });
      if (
        text.includes("{@item Lamp|") &&
        text.includes("10 flasks of {@item Oil")
      )
        options.push({
          w,
          method: "Lamp",
          carried: name,
          stock: 10,
          seconds: 21600,
          bright: 15,
          dim: 45,
        });
    }
    if (u.offer(w, "Produce Flame"))
      options.push({
        w,
        method: "Produce Flame",
        carried: "hand",
        seconds: 600,
        bright: 20,
        dim: 40,
      });
  }
  // Prefer a hands-free source in the party; a single holder pays.
  const best = options.sort(
    (x, y) =>
      Number(x.method !== "Light") - Number(y.method !== "Light") ||
      Number(x.method === "Produce Flame") -
        Number(y.method === "Produce Flame") ||
      y.bright - x.bright ||
      y.dim - x.dim,
  )[0];
  if (!best) return null;
  const { w, method, stock, seconds, bright, dim, carried, cast } = best;
  const known = options.map((q) => [q.w.id, q.method, q.carried]);
  const light = { known, id: w.id, method, carried, bright, dim };
  const before = w.a.slots.slice();
  if (cast) {
    const { req, state, quote } = cast;
    const { cost } = quote;
    assert.ok(
      cost.spell === "Light" &&
        cost.duration === 6 &&
        !cost.slotRank &&
        cost.channel === "main",
    );
    assert.equal(
      cost.printRef.sourceId,
      "XPHB:5etools-src/data/spells/spells-xphb.json#/spell/209",
    );
    assert.ok(w.h.held(carried));
    assert.ok(w.m.io.commit(req, { ...quote, expectedVersion: state.version }));
    light.grant = req.claim.grantId;
  } else if (method === "Produce Flame") {
    u.next(w);
    assert.ok(u.act(w, method, w.id));
    w.flame = true;
    u.clock.turn = null;
  } else {
    const ware = method === "Torch" ? "Torch" : "Oil";
    w.spentLight ??= new Map();
    const left = stock - (w.spentLight.get(ware) ?? 0);
    assert.ok(w.h.held(carried) && left > 0);
    w.spentLight.set(ware, stock - left + 1);
    light.fuel = [ware, left, left - 1];
    w.h.revision++;
  }
  assert.deepEqual(w.a.slots, before);
  light.from =
    at() + (method === "Hooded Lantern" || method === "Lamp" ? 12 : 6);
  light.until = light.from + seconds;
  return light;
}

export function continueAt(
  j,
  prior,
  limited,
  added,
  proceed,
  meeting,
  u,
  r,
  t,
  eye,
  opening,
  result,
  cleared = false,
) {
  const idx = meeting.key[1],
    old = prior[idx],
    original = limited[idx],
    chosen = added[idx];
  const now = () => u.clock.now - r.arrival;
  const report = {
    key: meeting.key,
    prior: hash(old),
    earlier: hash(original),
    comparison: hash(chosen),
    eligible: false,
  };
  const end = (stop) => ({ ...report, stop, at: now() });
  let fork = meeting;
  const looted = cleared === "after-robbery";
  if (looted)
    assert.ok(
      meeting.mode === "robbed" && !meeting.priorReceipt && !meeting.wagon,
    );
  if (meeting.status !== "four-returned" || looted)
    assert.deepEqual(old, meeting);
  else assert.equal(old.status, "team-at-post");
  // This route first completes the chosen freight journey. Do not also
  // keep the earlier time, untouched tent or a second copy of the wagon.
  if (meeting.status === "returned-cargo" && meeting.wagon.team.length === 4)
    fork = afterTown(meeting, u, r);
  let post = null,
    saved = null,
    linkSeat = null,
    origin;
  if (
    ["whole-reunion", "four-returned", "village-return"].includes(fork.status)
  ) {
    const visit = travel(fork, fork, u, r, t, eye, opening, result);
    if (looted) {
      assert.equal(fork.status, "four-returned");
      report.retried = visit;
    } else if (cleared && fork.status === "whole-reunion") {
      assert.ok(
        clear.has(result.stop) &&
          visit.stop === "cleared-return" &&
          !visit.watch.roster.length,
      );
      report.regrouped = visit;
    } else if (!chosen.same) assert.equal(hash(visit), hash(chosen.visit));
    else if (fork.status !== "village-return")
      assert.equal(hash(visit), hash(original));
    else {
      assert.ok(
        clear.has(result.stop) &&
          visit.stop === "cleared-return" &&
          !visit.watch.roster.length,
      );
      report.afterFreight = {
        lodging: fork.lodging,
        after: fork.after,
        arrived: visit.arrived,
        armor: visit.armor,
        at: visit.arrive,
      };
    }
    if (visit.stop !== "cleared-return" && !clear.has(visit.stop))
      return end("unsecured-return");
    post = visit.next;
    origin =
      visit.stop === "cleared-return" ? "secured-approach" : "second-contact";
    saved = visit.contact?.result;
    linkSeat = visit.watch.alert;
  } else if (fork.status === "team-at-post" && clear.has(result.stop)) {
    post = result;
    saved = opening;
    origin = "first-contact";
    linkSeat = t.guardReport === null ? null : t.guardReport - r.arrival;
  } else return end("no-complete-departure");
  if (u.persons.some((w) => w.a.dead)) return end("fallen-member");
  assert.ok(u.persons.length === 4 && u.persons.every((w) => !w.ko && !w.out));
  report.entry = origin;
  report.alarm = linkSeat;
  report.cargo = !!(meeting.priorReceipt || meeting.wagon?.confirmed);
  report.start = now();
  report.opening = u.persons.map(assets);
  if (post) {
    assert.ok(post.guard.every((v) => v[1] === 0));
    for (const w of u.persons) {
      const z = post.final.find((m) => m.id === w.id);
      assert.ok(
        z && z.hp === w.a.hp && z.ammo === w.h.ammo && z.lay === w.a.lay,
      );
      assert.deepEqual(z.slots, w.a.slots);
      assert.deepEqual(w.pos, z.point);
    }
  }
  // Only members whose last wound was actually stabilized can wake.
  const stalled = u.persons.filter((w) => !w.a.hp);
  report.care = [];
  if (stalled.length) {
    assert.ok(post && u.persons.some((w) => w.a.hp > 0));
    const events = [];
    for (const w of stalled) {
      assert.ok(w.a.stable);
      const id = w.id;
      let last = null;
      for (const [time, by, what, x] of saved.logs) {
        if (what === "Help" && x[0] === id && x[2]) last = time;
        if (what === "save" && by === id && x[5]) last = time;
        if (what === "healed" && x[0] === id) last = null;
      }
      for (const [rd, time, by, what, ...x] of post.history) {
        if (what === "first-aid" && x[0] === id && x[2]) last = time;
        if (what === "death-check" && by === id && x[3]) last = time;
        if (what === "heal" && x[0] === id) last = null;
      }
      assert.ok(last !== null);
      const hours = face(r.seed, 4, "1A-stable", id, last);
      events.push([last + hours * 3600, id, last, hours]);
    }
    for (const rec of events.sort((a, b) => a[0] - b[0])) {
      const [wake, id] = rec;
      assert.ok(wake >= now());
      u.clock.now = r.arrival + wake;
      const w = u.persons.find((v) => v.id === id);
      w.a.hp = 1;
      w.a.stable = false;
      w.a.successes = w.a.failures = 0;
      w.prone = true;
      report.care.push(rec);
    }
  }
  // After combat, move each traveler to the same stage area, charging
  // the board path. The descent party does not teleport back to H1.
  report.back = [];
  if (post) {
    const queue = [
      [10, 12],
      [9, 12],
      [9, 13],
      [8, 13],
    ];
    const idOrder = u.persons
      .slice()
      .sort(
        (a, b) =>
          board.range(r.ruler, a.pos, queue[0]) -
          board.range(r.ruler, b.pos, queue[0]),
      );
    for (const w of idOrder) {
      const walk = board.walk({
        grid: r.ruler,
        start: w.pos,
        budget: 600,
        occupied: u.persons.filter((m) => m !== w).map((m) => m.pos),
        blocked: [],
        goal: (p) => queue.some((z) => hash(p) === hash(z)),
        allowed: (p) => board.inside(p) !== "kennel",
      });
      assert.ok(walk.need !== null && walk.need === walk.paid);
      const due =
        6 *
        Math.ceil(
          (walk.paid + (w.prone ? Math.ceil(w.a.p.speed / 2) : 0)) /
            w.a.p.speed,
        );
      report.back.push([w.id, w.pos, walk, due]);
      w.pos = walk.end;
      w.prone = false;
      u.clock.now += due;
    }
    assert.equal(new Set(u.persons.map((w) => w.pos.join(","))).size, 4);
  }
  for (const w of u.persons) {
    u.next(w);
    w.dodge = w.shield = false;
    if (w.a.con === "Bless" && w.blessUntil <= now()) w.a.con = "";
    if (w.h.armorUntil && u.clock.now >= w.h.armorUntil) w.h.ac = w.kit.baseAC;
    w.a.rageOn = false;
  }
  u.clock.turn = null;
  if (process.env.WEST_PAUSE === "actual" && post) {
    const stopover = respite(u, r, now, post.guard);
    if (stopover) report.stopover = stopover;
  }
  report.billStart = u.receipts.length;
  const light = lighting(u, u.persons.map(turned), now);
  report.light = light;
  if (!light) return end("lighting-open");
  u.clock.now = r.arrival + light.from;
  if (now() >= clockCap) return end("elapsed");
  report.depart = now();
  report.party = u.persons.map(assets);
  report.prep = u.receipts.slice(report.billStart);
  const pass = end("western-window");
  if (!proceed) return pass;
  const gameSeed = face(r.seed, 1073741823, "1A-west", 1);
  begin(gameSeed, "event");
  register(u.day, u.persons.map(turned));
  const battle = during(gameSeed, "west", () => proceed(u, r, pass, gameSeed));
  return { ...pass, battle: battle.result, choosing: battle.rolls };
}
export function prepare(j, proceed = null) {
  const prior = load("return-one", j),
    limited = load("revisit", j),
    newer = load("symmetric", j);
  return outgoing(
    j,
    (...args) => continueAt(j, prior, limited, newer, proceed, ...args),
    true,
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, lo, hi] = process.argv.slice(2);
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(prepare(j)), { level: 1 }),
      { flag: "wx" },
    );
}
