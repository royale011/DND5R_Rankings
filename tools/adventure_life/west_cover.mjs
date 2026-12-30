// The result at the west lip is a waypoint, not proof of a hostage's
// release. Only a party that really carries the injured to cover can
// rely on the elapsed time there, and that is not a free short rest.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync, gunzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { createHash } from "node:crypto";
import { link, root, edition } from "./company.mjs";

const { face } = await link("outpost_gate");
const file = resolve(process.env.MTH, "adventure/return_map.mjs");
const sha = (s) => createHash("sha256").update(s).digest("hex");
assert.equal(
  sha(readFileSync(file)),
  JSON.parse(readFileSync(resolve(process.env.MTH, "manifest.json")))[
    "adventure/return_map.mjs"
  ],
);
const map = await import(pathToFileURL(file));
const sheets = JSON.parse(readFileSync(resolve(root, edition, "packet.json")));
const read = (dir, j) =>
  JSON.parse(gunzipSync(readFileSync(resolve(dir, j + ".gz"))));
const digest = (x) => sha(JSON.stringify(x));
const limit = 72 * 3600;
const same = (a, b) => a[0] === b[0] && a[1] === b[1];
const onLip = (p) => same(p, map.lip);
const id = (w) => w.id;
const able = (w) => !!w.hp && !w.dead;
const living = (w) => !w.dead;

function standingAtEnd(b) {
  const down = new Set();
  const stabilized = new Map();
  for (const [, t, k, what, ...x] of b.moves) {
    if (what === "stand") down.delete(k);
    if (what === "swept") down.add(x[0]);
    if (what === "injury" && !x[5]) {
      down.add(x[1]);
      stabilized.delete(x[1]);
    }
    if (what === "save" && x[0] === "rubble-save" && !x.at(-1)) down.add(x[1]);
    if (what === "recover") stabilized.delete(x[1]);
    if (what === "first-aid" && x[2]) stabilized.set(x[0], t);
    if (what === "death") {
      if (x[2]) stabilized.delete(k);
      if (x[5]) stabilized.set(k, t);
    }
  }
  return { down, stabilized };
}

export function carry(row, road, recover = true) {
  const b = row.battle,
    grid = row.key[4];
  const state = {
    key: row.key,
    earlier: digest(row),
    eligible: false,
    at: row.at,
  };
  const stop = (reason) => ({ ...state, reason });
  if (!b) return stop("before-west");
  state.at = b.at;
  state.start = b.at;
  if (b.key === "upper") return stop("already-up");
  if (!["stable", "loss"].includes(b.key)) return stop("unsettled");
  const crew = b.final.filter(living),
    upright = crew.filter(able);
  if (!upright.length) return stop("no-helper");
  if (b.snake || b.water || (b.watch && b.spent < 2)) return stop("unsafe");
  // When someone is across an intact ledge the trip back can start
  // another rockfall. Do not promise safe passage from that side.
  if (!b.disrupted && (b.queue.length || upright.some((w) => onLip(w.point))))
    return stop("exposed-return");
  const { down, stabilized } = standingAtEnd(b);
  const patients = crew.filter((w) => !w.hp);
  assert.ok(patients.every((w) => w.stable && stabilized.has(w.id)));
  if (!patients.length) return stop("survivors-standing");
  const events = b.lamp.events;
  const last = events.findLast((e) => e[1] === "relit");
  const until = last ? last[6] : row.light.until;
  const source = last ? last[4] : row.light.method;
  let held = b.lamp.holder;
  let pickup = null;
  if (
    recover &&
    !held &&
    b.lamp.physical &&
    b.lamp.ground &&
    !b.lamp.extinct &&
    b.at + 12 < until
  ) {
    // Within reach of the already visible object. Free a hand before
    // taking it up. Someone with a shield can carry it but not also drag.
    const spot = b.lamp.ground;
    const hands = upright.filter(
      (w) =>
        !b.queue.includes(w.id) &&
        Math.max(...w.point.map((v, i) => Math.abs(spot[i] - v))) <= 1,
    );
    hands.sort(
      (u, v) => Number(!!dict(u.gear).Shield) - Number(!!dict(v.gear).Shield),
    );
    if (hands.length) {
      const pick = hands[0];
      held = pick.id;
      pickup = { by: held, point: pick.point, spot, stow: 6, take: 6 };
    }
  }
  const bearer = crew.find((w) => id(w) === held);
  // A light cast on the amulet of a stable patient can travel with
  // that patient. A loose torch needs an actual hand and pickup.
  if (
    b.lamp.extinct ||
    until <= b.at ||
    !bearer ||
    source === "Dancing Lights" ||
    (!able(bearer) && source !== "Light")
  )
    return stop("lamp-needed");
  const entries = crew.map((w) => {
    const key = road.picks[Number(id(w).slice(-1))];
    const a = (key.startsWith("Ref:") ? sheets.control : sheets.selections[key])
      .profile;
    assert.equal(a.cls, w.job);
    const shield = dict(w.gear).Shield > 0;
    const free =
      2 - Number(shield) - Number(held === w.id && source !== "Light");
    return {
      id: w.id,
      up: able(w),
      stable: !w.hp && w.stable,
      hand: able(w) && free > 0,
      point: w.point,
      pace: a.speed,
      rank: Math.max(0, b.queue.indexOf(w.id)),
      rise: down.has(w.id) ? Math.ceil(a.speed / 2) : 0,
    };
  });
  const plan = map.coverPlan(entries, grid);
  if (!plan) return stop("missing-hands");
  if (!b.disrupted && plan.pairs.some((p) => p.path.some(onLip)))
    return stop("exposed-return");
  // A rescuer may cross an ally but cannot stop in the ally's space.
  // Walkers near the exit can move out ahead of the bearer. A blocked
  // grip needs another plan, never an instantaneous displacement.
  const freeWalkers = new Set(
    entries
      .filter((m) => m.up && !plan.pairs.some((p) => p.by === m.id))
      .map(id),
  );
  const blocking = plan.pairs.some((p) =>
    b.final.some(
      (w) => id(w) !== p.by && !freeWalkers.has(id(w)) && same(w.point, p.end),
    ),
  );
  if (blocking) return stop("blocked-grip");
  // Pay to stow equipment, reach a conscious or unconscious patient,
  // secure their belongings and take a grip. Party travels in file.
  const packaging = plan.pairs.map((p) => [
    p.by,
    p.patient,
    p.reach,
    p.hold,
    6,
    6,
  ]);
  const setting = packaging.reduce(
    (s, q) => s + q.slice(2).reduce((a, b) => a + b, 0),
    0,
  );
  const clear = b.at + (pickup ? 12 : 0) + setting + plan.travel;
  if (until <= clear) return stop("insufficient-duration");
  if (clear >= limit) return stop("time-for-evacuation");
  state.carry = {
    source,
    held,
    until,
    entries,
    packaging,
    plan,
    clear,
    ...(recover ? { pickup } : {}),
  };
  // Never consult a recovery die to select who will be saved.
  state.wakes = patients
    .map((w) => {
      const at = stabilized.get(id(w));
      const duration = face(row.key[2], 4, "1A-west-stable", id(w), at);
      const due = at + 3600 * duration;
      assert.ok(due > clear);
      return [id(w), at, duration, due];
    })
    .sort((a, b) => a[3] - b[3]);
  state.at = Math.min(limit, state.wakes.at(-1)[3]);
  state.wait = state.at - clear;
  state.moved = crew.map(id);
  state.status = crew.map((w) => {
    const due = state.wakes.find((m) => m[0] === id(w))?.[3];
    return [
      id(w),
      w.hp || Number(due <= state.at),
      w.hd,
      w.slots,
      w.lay,
      w.ammo,
      w.gear,
    ];
  });
  if (!state.status.every((s) => s[1])) return stop("awake-later");
  return stop(crew.length === 4 ? "awake-at-cover" : "survivors-at-cover");
}
function dict(pairs) {
  return Object.fromEntries(pairs);
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, first, end] = process.argv.slice(2);
  const source = resolve(
    process.env.RIDGE,
    process.env.WEST_PAUSE === "actual" ? "torches-rested" : "torches-first",
    process.env.LIFE_FORK,
  );
  for (let j = +first; j < +end; j++) {
    const road = read(resolve(process.env.LC, "road-2"), j).rows;
    const rows = read(source, j).map((row, i) =>
      carry(row, road[i], process.env.WEST_PICKUP !== "off"),
    );
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(rows), { level: 1 }),
      { flag: "wx" },
    );
  }
}
