// The case starts several days into the trip. Do not treat rations from
// an unknown number of previous days, a delivery, or a confiscated kit
// as party property. Stock below is conditional, not an eating event.
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { gzipSync } from "node:zlib";
import assert from "node:assert/strict";
import { terms } from "./den_terms.mjs";
import { assets, lighting } from "./west_arrival.mjs";
import { share } from "./west_share.mjs";
import { stamp, fetch } from "./den_entry.mjs";
import { room, feet, at } from "./den_board.mjs";
const packData = JSON.parse(
  readFileSync(resolve(process.env.W, "5etools-src/data/items.json")),
).item;
const packs = packData
  .filter((e) => e.source === "XPHB" && e.name.endsWith("'s Pack"))
  .map((e) => {
    const n = +(
      String(e.entries).match(/(\d+) days of \{@item Rations\|/)?.[1] ?? 0
    );
    return [e.name, n];
  });
const stores = (w) => [w.id, [...(w.spentLight ?? [])]];
const faceCount = (days) => Array.from({ length: days }, (_, idx) => idx + 2);
function supplies(p, t) {
  const held = [];
  for (const w of p)
    for (const [name, quantity] of packs)
      if (quantity && w.h.held(name)) held.push([w.id, name, quantity]);
  const offered = p
    .filter((w) => w.rationsOffered)
    .map((w) => [w.id, w.rationsOffered]);
  assert.ok(
    offered.length <= 1 &&
      offered.every(
        ([k, v]) => v === 1 && held.some((q) => q[0] === k && q[2] >= v),
      ),
  );
  const total = held.reduce((n, q) => n + q[2], 0) - offered.length;
  const days = Math.ceil(t / 86400);
  const previous = faceCount(4).map((n) => {
    const keep = (days + n) * p.length;
    const left = Math.max(0, total - keep);
    return {
      daysBefore: n,
      throughToday: days,
      kept: keep,
      left,
      one: left >= 1,
      three: left >= 3,
    };
  });
  return { held, total, previous, ...(offered.length ? { offered } : {}) };
}
export function inspect(state, prior, initial, keep, cfg) {
  const { ctx, record, b, result } = state;
  const { u, r, now, clock } = ctx;
  assert.equal(stamp(result), stamp(prior));
  const p = u.persons;
  assert.deepEqual(p.map(assets), result.after);
  assert.ok(
    result.stock === 1 &&
      result.accepted &&
      result.captive === "bound" &&
      p.every((w) => w.a.hp > 0 && !w.a.dead),
  );
  const stock = p.map(stores);
  const handoff = {
    key: record.key,
    eligible: false,
    from: stamp(prior),
    western: stamp(initial),
    stock,
    branch: prior.origin,
    before: p.map(assets),
    at: now(),
    sent: initial.alarm,
    westOrder: initial.battle.alarm,
    light: record.source,
    remaining: result.lightLeft,
    wing: {
      watch: ctx.outcome.watch,
      spent: ctx.outcome.spent,
      debris: ctx.outcome.disrupted,
    },
  };
  const end = (reason) => ({
    ...handoff,
    now: now(),
    reason,
    after: p.map(assets),
    inventory: p.map(stores),
  });
  const hall = room(cfg.den, r.ruler);
  const leader = p.find((w) => w.id === result.speaker);
  const occupants = b.ranks.filter((q) => q[1] > 0).map((q) => q[2]);
  const unoccupied = (point) => !occupants.some((o) => at(o, point));
  const path = (w, target, near = false) =>
    hall.walk({
      start: w.pos,
      remain: 300,
      allies: [],
      enemy: occupants,
      forbidden: [b.prisoner.pos],
      goal: (q) => Math.max(0, feet(r.ruler, q, target) - (near ? 5 : 0)),
    });
  handoff.query = [leader.id, now(), "directions"];
  clock.now += 6;
  // Carry gear out of the chamber, paying from the previous position. The
  // truce permits passing other heroes but not occupying the guard's spot.
  const exits = [];
  for (const w of p) {
    const q = path(w, [6, 5, 0]);
    if (!at(q.p, [6, 5, 0]) || !unoccupied(q.p))
      return end("guard-obstruction");
    exits.push([w.id, w.a.p.speed, q, 6 * Math.ceil(q.paid / w.a.p.speed)]);
  }
  let location = result.ground;
  let keeper = p.find((w) => w.id === record.source.keeper);
  let name = record.source.name;
  let until = record.source.until;
  if (record.source.object && location && until > now()) {
    // Get an unclaimed light from the ground only if someone can
    // actually reach its position or the adjacent space on the way out.
    const offers = [];
    for (const w of p) {
      for (const [i, step] of exits
        .find((t) => t[0] === w.id)[2]
        .path.entries())
        if (at(step, location) || hall.adjacent(step, location)) {
          offers.push({ id: w.id, step, i });
          break;
        }
    }
    const who = offers.sort((a, b) => a.i - b.i)[0];
    if (who) {
      handoff.take = { ...who, from: location, paid: 6 };
      keeper = p.find((w) => w.id === who.id);
      location = null;
      clock.now += 6;
    }
  }
  handoff.exits = exits;
  // The four people can leave in file. Charge every travel leg, including
  // an approach made before another traveler moves into the same space.
  clock.now += exits.reduce((s, q) => s + q[3], 0);
  for (const [i, w] of p.entries()) {
    w.pos = cfg.den.entry[i].slice();
    w.a.rageOn = false;
    if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
    if (w.a.con === "Dancing Lights" && now() >= record.source.until)
      w.a.con = "";
    if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
      w.h.ac = w.kit.baseAC;
      w.h.armorUntil = 0;
    }
  }
  const fees = u.receipts.length;
  const wet = new Set(
    initial.battle.moves.filter((v) => v[3] === "flood").flatMap((v) => v[5]),
  );
  handoff.wet = [...wet];
  handoff.afterTravel = now();
  if (location || until <= now() + 30 || name === "Dancing Lights") {
    // No assumed dryness after the wait. Check a proper recast, dry
    // fire starter or the team's proven shared fuel before considering
    // a minute of moving Dancing Lights.
    const light =
      lighting(
        u,
        p.map((w) => w.id),
        now,
        wet,
      ) ?? share(p, wet, now);
    if (light) {
      keeper = p.find((w) => w.id === light.id);
      name = light.method;
      handoff.replacement = light;
      until = light.until;
      clock.now = r.arrival + light.from;
    } else {
      const may = p.find((w) => !w.a.con && u.offer(w, "Dancing Lights"));
      if (!may) return end("light-needed");
      u.next(may);
      assert.ok(u.act(may, "Dancing Lights", may.id));
      clock.turn = null;
      clock.now += 6;
      name = "Dancing Lights";
      keeper = may;
      until = now() + 60;
      handoff.replacement = { id: may.id, method: name, from: now(), until };
    }
  }
  handoff.invoice = u.receipts.slice(fees);
  const physical = ["Torch", "Lamp", "Hooded Lantern"].includes(name);
  const carries = (w) =>
    w.h.held("Shield") ||
    w.h.held("Greataxe") ||
    !!w.h.inHand ||
    (w.h.ammo > 0 && (w.h.held("Longbow") || w.h.held("Shortbow")));
  if (physical && carries(keeper)) {
    const candidate = p.find((w) => !carries(w));
    if (candidate) {
      handoff.handover = [keeper.id, candidate.id, now(), 6];
      keeper = candidate;
      clock.now += 6;
    }
  }
  if (now() >= 259200) return end("observation");
  if (now() >= until) return end("expired");
  handoff.depart = { name, keeper: keeper.id, until, object: physical };

  const line = p
    .slice()
    .sort((a, b) => 2 * b.h.ac + b.a.hp - (2 * a.h.ac + a.a.hp) || a.i - b.i);
  for (const [i, w] of line.entries()) w.pos = cfg.den.entry[i].slice();
  // Formation is chosen without advance access to guard positions.
  handoff.line = line.map((w) => w.id);
  handoff.form = 6;
  clock.now += handoff.form;
  assert.ok(now() < until && now() < 259200);
  handoff.food = supplies(p, clock.now);
  const witness = end("provisioned");
  if (keep) keep({ ...state, witness });
  return witness;
}
export function convoy(j, cfg, continueWith = null) {
  const label =
    process.env.H6_POLICY === "request" ? "terms-early" : "terms-after";
  const before = fetch(label, j),
    initial = fetch("torches-rested", j);
  const outputs = new Map();
  if (before.some((v) => v.reason === "can-continue")) {
    const replay = terms(j, cfg, (state) => {
      const i = state.record.key[1];
      outputs.set(i, inspect(state, before[i], initial[i], continueWith, cfg));
    });
    assert.equal(stamp(before), stamp(replay));
  }
  return before.map(
    (v, i) =>
      outputs.get(i) ?? {
        key: v.key,
        from: stamp(v),
        eligible: false,
        reason: "earlier-stop",
      },
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [folder, lo, hi] = process.argv.slice(2),
    cfg = JSON.parse(readFileSync(resolve(folder, "..", "sources.json")));
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(folder, j + ".gz"),
      gzipSync(JSON.stringify(convoy(j, cfg)), { level: 1 }),
      { flag: "wx" },
    );
}
