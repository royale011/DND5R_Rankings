// Carry the same four actors through the western threshold. A signed
// wagon and a living hostage remain distinct and independently payable.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync, gunzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { assets, lighting } from "./west_arrival.mjs";
import { joined } from "./west_again.mjs";
import { share } from "./west_share.mjs";
import { data, link } from "./company.mjs";
const { face } = await link("outpost_gate");
export const stamp = (o) =>
  createHash("sha256").update(JSON.stringify(o)).digest("hex");
const root = process.env.RIDGE,
  branch = process.env.LIFE_FORK;
export const fetch = (tag, j) =>
  JSON.parse(gunzipSync(readFileSync(resolve(root, tag, branch, j + ".gz"))));
const seat = (w) => w.id;
const active = (v) => ["already-up", "returned-upper"].includes(v.reason);
function patrol(den, r, at) {
  const mob = (id, label, point, hp, arrival) => {
    const q = data.enemies[label][r.edition],
      boss = label === "Goblin Boss";
    assert.equal(q.source, den.foes[r.edition][label]);
    const bow = r.edition === "XMM" || !boss;
    return {
      id,
      label,
      point,
      hp: hp ?? q.hp,
      arrival,
      armor: (q.ac.ac ?? q.ac) - (bow ? 2 : 0),
      bow,
      budget: r.edition === "XMM" ? null : boss ? 2 : 20,
    };
  };
  const guards = den.lower.map((p, i) =>
    mob("den-goblin-" + (i + 1), "Goblin", p),
  );
  const arrivals = r.foes.filter((f) => f[2] === "escaped");
  assert.ok(arrivals.length <= 1);
  if (arrivals.length) {
    const [name, hp, , eta] = arrivals[0];
    assert.ok(hp > 0 && Number.isInteger(eta));
    if (eta <= r.arrival + at)
      guards.push(mob(name, "Goblin", den.runner, hp, eta));
  }
  const leaders = den.bosses.map((p, i) =>
    mob(i ? "Yeemik" : "Errk", "Goblin Boss", p),
  );
  return [...guards, ...leaders];
}
const stocked = (w) => [w.id, [...(w.spentLight ?? [])]];
export function crossing(next, seen, ctx, earlier, row, sources) {
  const { u, r, clock, now, pass, outcome } = ctx;
  const entered = now(),
    party = u.persons;
  assert.ok(
    outcome.key === "upper" && entered === outcome.at && entered === row.at,
  );
  assert.deepEqual(outcome.final, party.map(assets));
  const result = {
    key: row.key,
    prior: stamp(row),
    path: stamp(earlier),
    eligible: false,
    entry: row.reason,
    at: entered,
    cargo: earlier.cargo,
    arrival: r.arrival,
    west: stamp(outcome),
    before: outcome.final,
    queue: outcome.queue.slice(),
    gear: party.map(stocked),
    postAlarm: earlier.alarm,
    westAlarm: outcome.alarm,
    spent: outcome.spent,
  };
  const stop = (reason) => ({ ...result, reason, now: now() });
  const invoice = u.receipts.length;
  const lamp = outcome.lamp;
  const relit = lamp.events.findLast((e) => e[1] === "relit");
  const origin = relit ? relit[4] : pass.light.method;
  let until = relit ? relit[6] : pass.light.until;
  let keeper = lamp.holder;
  let name = origin;
  const wet = new Set(
    earlier.battle.moves.filter((e) => e[3] === "flood").flatMap((e) => e[5]),
  );
  const pc = (k) => party.find((w) => w.id === k);
  const den = sources.den;
  // The first four ranks are the single-file approach just outside H6,
  // not four occupants of the same room square.
  const column = outcome.queue.map(pc);
  assert.equal(new Set(column).size, 4);
  for (const [i, w] of column.entries()) {
    w.pos = den.entry[i].slice();
    w.shield = w.prone = w.dodge = false;
    w.a.react = true;
    assert.ok(!w.a.dead && w.a.hp > 0);
  }
  clock.turn = null;
  clock.now += 6;
  if (!keeper || !ctx.source.active() || until <= now() + 6) {
    const fuel =
      lighting(u, party.map(seat), now, wet) ?? share(party, wet, now);
    if (!fuel) return stop("light-unavailable");
    result.replacement = fuel;
    name = fuel.method;
    keeper = fuel.id;
    until = fuel.until;
    clock.now = r.arrival + fuel.from;
  }
  if (name === "Dancing Lights") {
    assert.equal(pc(keeper).a.con, name);
    u.next(pc(keeper));
    assert.ok(pc(keeper).a.bonus);
    pc(keeper).a.bonus = false;
    clock.turn.bonus = true;
    result.movedLights = [
      keeper,
      now(),
      [
        [6, 5, 0],
        [7, 5, 0],
        [8, 5, 0],
        [9, 5, 0],
      ],
    ];
    clock.now += 6;
    clock.turn = null;
  }
  for (const w of party) {
    if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
      w.h.armorUntil = 0;
      w.h.ac = w.kit.baseAC;
    }
    if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
  }
  if (now() >= 259200) return stop("time-observed");
  if (until <= now()) return stop("light-ended");
  result.source = {
    name,
    keeper,
    until,
    object: ["Torch", "Lamp", "Hooded Lantern"].includes(name),
  };
  result.fees = u.receipts.slice(invoice);
  result.inventory = party.map(stocked);
  const guards = patrol(den, r, now());
  result.roster = guards;
  result.captive = {
    id: "Sildar",
    hp: 1,
    max: 27,
    point: den.guideAt,
    bound: true,
    ac: 10,
  };
  result.line = party.map(assets);
  assert.equal(
    new Set(
      [...result.line, ...guards, result.captive].map((v) => v.point.join(",")),
    ).size,
    party.length + guards.length + 1,
  );
  result.seed = face(r.seed, 1073741823, "1A-den", 1);
  const record = stop("at-door");
  if (next) {
    const gate = seen[row.key[1]];
    assert.equal(stamp(record), stamp(gate));
    return { ...record, fight: next(ctx, record, den) };
  }
  return record;
}
export function reachDen(j, sources, next = null) {
  const early = fetch("torches-rested", j),
    verified = fetch("shared-rested", j);
  const known = next ? fetch("den-ready", j) : null;
  const live = new Map();
  if (verified.some(active)) {
    const check = joined(j, sources, (ctx) => {
      const i = ctx.pass.key[1];
      if (ctx.outcome.key !== "upper") return;
      assert.ok(!live.has(i));
      live.set(i, ctx);
    });
    assert.equal(stamp(check), stamp(verified));
  }
  const cases = verified.map((a, i) => {
    assert.equal(a.key[0], j);
    assert.equal(a.key[1], i);
    if (!active(a)) {
      assert.ok(!live.has(i));
      return {
        key: a.key,
        prior: stamp(a),
        path: stamp(early[i]),
        eligible: false,
        reason: "earlier-stop",
        at: a.at,
        entry: a.reason,
      };
    }
    assert.ok(live.has(i));
    return crossing(next, known, live.get(i), early[i], a, sources);
  });
  if (next)
    for (const [i, { fight, ...item }] of cases.entries()) {
      assert.equal(stamp(known[i]), stamp(item));
      assert.equal(!!fight, item.reason === "at-door");
    }
  return cases;
}
export function run(next = null) {
  const [dest, first, end] = process.argv.slice(2);
  const sources = JSON.parse(readFileSync(resolve(dest, "..", "sources.json")));
  for (let j = +first; j < +end; j++)
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(reachDen(j, sources, next)), { level: 1 }),
      { flag: "wx" },
    );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) run();
