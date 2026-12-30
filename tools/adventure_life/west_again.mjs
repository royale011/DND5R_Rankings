// Reopen only a real, paid trip to shelter, with exactly the party
// that was carried out. Stop before any unverified change to the post.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { gunzipSync, gzipSync } from "node:zlib";
import { link } from "./company.mjs";
import { assets, lighting } from "./west_arrival.mjs";
import { play, replay } from "./western_crossing.mjs";
import { carry } from "./west_cover.mjs";
import { respite } from "./west_wait.mjs";
import { share } from "./west_share.mjs";
const { face } = await link("outpost_gate");
const { begin, register } = await link("well_dice");
const { during } = await link("field_picker");
const stamp = (obj) =>
  createHash("sha256").update(JSON.stringify(obj)).digest("hex");
const read = (dir, j) =>
  JSON.parse(gunzipSync(readFileSync(resolve(dir, j + ".gz"))));
const mode = process.env.WEST_PAUSE === "actual" ? "rested" : "first";
const day = 72 * 3600;

export function walkBack(row, evac, state, sources, next) {
  const { u, r, clock, now } = state;
  const b = row.battle,
    p = u.persons;
  assert.ok(
    !b.fallen.length &&
      p.length === 4 &&
      evac.status.length === 4 &&
      b.at === now(),
  );
  assert.deepEqual(p.map(assets), b.final);
  const result = { prior: stamp(evac), key: row.key, eligible: false };
  const stop = (reason) => ({ ...result, reason, at: now() });
  const stash = u.receipts.length;
  clock.now = r.arrival + evac.at;
  clock.turn = null;
  const legs = [];
  for (const [i, w] of p.entries()) {
    const [k, hp, hd, slots, lay, ammo, gear] = evac.status[i];
    const a = w.a;
    assert.equal(k, w.id);
    assert.deepEqual(
      [hd, slots, lay, ammo, gear],
      [a.hd, a.slots, a.lay, w.h.ammo, [...w.h.have]],
    );
    assert.ok(!a.dead && hp > 0);
    if (!a.hp) {
      const wake = evac.wakes.find((q) => q[0] === w.id);
      assert.ok(wake && wake[3] <= now() && a.stable && hp === 1);
      a.hp = 1;
      a.stable = false;
      a.successes = a.failures = 0;
    }
    w.prone = w.dodge = w.shield = w.flame = false;
    w.inspiration = w.agathys = w.bless = null;
    a.con = "";
    a.rageOn = false;
    if (evac.at - b.at >= 3600) a.temp = 0;
    if (w.h.armorUntil && w.h.armorUntil <= clock.now) {
      w.h.ac = w.kit.baseAC;
      w.h.armorUntil = 0;
    }
    assert.equal(a.hp, hp);
    // New turns after the long wait, without granting rest completion.
    u.next(w);
    legs.push([k, a.p.speed, 6 * Math.ceil(120 / a.p.speed)]);
  }
  clock.turn = null;
  const individual = process.env.WEST_TEND === "individual";
  if (individual) {
    // A character at 0 HP cannot start a Short Rest. At the protected
    // bend begin a new one, if justified, after the last actual wake.
    result.pause = respite(u, r, now, evac, true);
    result.wind = [];
    for (const [patient] of evac.wakes) {
      const w = p.find((o) => o.id === patient);
      if (w.a.hp * 2 > w.a.p.hp || !w.a.wind) continue;
      u.next(w);
      const opt = w.m.martial
        ?.enumerate()
        .find((o) => o.resource === "Second Wind");
      if (!opt) continue;
      const a = w.a,
        previous = u.day.r.die,
        before = [a.wind, a.hp];
      const natural = face(r.seed, 10, "H4-personal", w.id);
      let draw = 0;
      u.day.r.die = (n) => {
        assert.equal(n, 10);
        draw++;
        return natural;
      };
      try {
        w.m.martial.commit(opt);
      } finally {
        u.day.r.die = previous;
      }
      assert.ok(
        !a.bonus &&
          draw === 1 &&
          a.hp === Math.min(a.p.hp, before[1] + natural + 1) &&
          a.wind === before[0] - 1,
      );
      result.wind.push([now(), w.id, before, natural, a.wind, a.hp]);
      clock.now += 6;
    }
    clock.turn = null;
  }
  // Six seconds for getting up, six seconds for equipping the
  // patient's own gear. Never create a spare or borrow another sheet.
  clock.now += 12;
  result.legs = legs;
  result.treatment = [];
  // Only actual, visible wounds, one initial check per recovered patient.
  // A capable patient can treat themselves; no free resources at shelter.
  if (process.env.WEST_TEND === "before" || individual) {
    for (const [patient] of evac.wakes) {
      const v = p.find((w) => w.id === patient);
      const a = v.a;
      if (2 * a.hp > a.p.hp) continue;
      let options = [];
      for (const w of p) {
        u.next(w);
        for (const spell of ["Cure Wounds", "Healing Word"]) {
          if (u.offer(w, spell))
            options.push({
              w,
              spell,
              score: (spell === "Cure Wounds" ? 9 : 5) + w.a.p.prime,
            });
        }
        if (w.a.lay > 0)
          options.push({ w, spell: "Lay on Hands", score: w.a.lay });
      }
      options.sort(
        (x, y) =>
          Math.min(y.score, a.p.hp - a.hp) - Math.min(x.score, a.p.hp - a.hp) ||
          Number(y.spell === "Lay on Hands") -
            Number(x.spell === "Lay on Hands") ||
          Number(y.w === v) - Number(x.w === v),
      );
      if (!options.length) continue;
      const { w, spell } = options[0];
      const ware = w.a;
      u.next(w);
      const before = [ware.lay, ware.slots.slice(), a.hp];
      const dice = [];
      let given;
      if (spell === "Lay on Hands") {
        given = Math.min(ware.lay, a.p.hp - a.hp);
        ware.lay -= given;
        ware.bonus = false;
      } else {
        assert.ok(u.act(w, spell, patient));
        const size = spell === "Cure Wounds" ? 8 : 4;
        for (let i = 0; i < 2; i++)
          dice.push(
            face(r.seed, size, "1A-west-camp", w.id, spell, patient, i),
          );
        given = ware.p.prime + dice[0] + dice[1];
      }
      a.hp = Math.min(a.p.hp, a.hp + given);
      const after = [ware.lay, ware.slots.slice(), a.hp];
      result.treatment.push({
        by: w.id,
        patient,
        spell,
        before,
        at: now(),
        after,
        dice,
        given,
      });
      clock.turn = null;
      clock.now += 6;
    }
  }
  clock.turn = null;
  result.paid = u.receipts.slice(stash);
  const wet = new Set(
    b.moves.filter((v) => v[3] === "flood").flatMap((v) => v[5]),
  );
  result.wet = [...wet];
  const light =
    lighting(
      u,
      p.map((w) => w.id),
      now,
      wet,
    ) ?? (process.env.WEST_POOL === "on" ? share(p, wet, now) : null);
  if (!light) return stop("needs-new-light");
  clock.now = r.arrival + light.from;
  result.relit = light;
  result.ready = u.receipts.slice(stash + result.paid.length);
  clock.now += Math.max(...legs.map((z) => z[2]));
  for (const w of p) {
    if (w.h.armorUntil && w.h.armorUntil <= clock.now) {
      w.h.ac = w.kit.baseAC;
      w.h.armorUntil = 0;
    }
  }
  if (now() >= day) return stop("later");
  const staging = [
    [10, 12],
    [9, 12],
    [9, 13],
    [8, 13],
  ];
  for (const [i, w] of p.entries()) w.pos = staging[i];
  result.returned = now();
  result.party = p.map(assets);
  const seed = face(r.seed, 1073741823, "1A-west", 2);
  begin(seed, "event");
  register(
    u.day,
    p.map((w) => w.id),
  );
  const pass = { key: row.key, party: result.party, light };
  const trial = during(seed, "west-return", () =>
    play(u, r, pass, seed, sources, next, b),
  );
  result.choices = trial.rolls;
  result.follow = trial.result;
  const second = result.follow;
  assert.equal(second.watch, b.watch);
  assert.equal(second.spent, b.spent);
  assert.ok(!second.snake && !second.water);
  assert.ok(!b.disrupted || second.disrupted);
  return stop("returned-" + second.key);
}
export function joined(j, sources, next = null) {
  const from = (name) =>
    read(
      resolve(process.env.RIDGE, name + "-" + mode, process.env.LIFE_FORK),
      j,
    );
  const original = from("torches"),
    evac = from("move");
  const road = read(resolve(process.env.LC, "road-2"), j).rows;
  const states = new Map();
  if (next || evac.some((m) => m.reason === "awake-at-cover")) {
    const rerun = replay(j, sources, (ctx) => {
      const i = ctx.pass.key[1];
      assert.ok(!states.has(i));
      states.set(i, ctx);
    });
    assert.equal(stamp(rerun), stamp(original));
  }
  return original.map((row, i) => {
    const earlier = evac[i],
      ctx = states.get(i);
    assert.equal(stamp(earlier), stamp(carry(row, road[i])));
    if (earlier.reason === "awake-at-cover")
      return walkBack(row, earlier, ctx, sources, next);
    if (next && earlier.reason === "already-up") next(ctx);
    return {
      key: row.key,
      prior: stamp(earlier),
      eligible: false,
      reason: earlier.reason,
      at: earlier.at,
    };
  });
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, first, end] = process.argv.slice(2);
  const sources = JSON.parse(readFileSync(resolve(dest, "..", "sources.json")));
  for (let j = +first; j < +end; j++)
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(joined(j, sources)), { level: 1 }),
      { flag: "wx" },
    );
}
