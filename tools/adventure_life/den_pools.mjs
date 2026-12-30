// This is the marked bridge approach. The shaft is an alternative,
// not a way to take two outcomes for a single party.
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";
import assert from "node:assert/strict";
import { assets } from "./west_arrival.mjs";
import { data, link } from "./company.mjs";
import { room, feet } from "./den_board.mjs";
import { stamp, fetch } from "./den_entry.mjs";
import { convoy } from "./den_supply.mjs";
import { clash } from "./den_clash.mjs";
const { face } = await link("outpost_gate");
function guard(name, point, ed, hp = null) {
  const wolf = name.startsWith("pool-wolf"),
    look = name === "bridge";
  const label = wolf ? "Wolf" : "Goblin",
    stat = data.enemies[label][ed];
  const ac = stat.ac.ac ?? stat.ac;
  return {
    id: name,
    point,
    label,
    hp: hp ?? stat.hp,
    armor: ac - 2 * Number(!wolf && !look),
    bow: !wolf && !look,
    budget: look || wolf ? 0 : ed === "XMM" ? null : 20,
    band: look ? "sentry" : wolf ? "pack" : "guards",
  };
}
export function east(input, past, boardData, next) {
  const { ctx, witness } = input;
  const { r, u, clock, now } = ctx;
  const party = u.persons,
    rule = r.ruler;
  assert.equal(stamp(witness), stamp(past));
  assert.deepEqual(party.map(assets), witness.after);
  assert.equal(witness.now, now());
  const roomData = boardData.bridge;
  const board = room(roomData, rule);
  const crew = witness.line.map((n) => party.find((w) => w.id === n));
  const units = Object.entries(roomData.ranks).map(([k, p]) =>
    guard(k, p, r.edition),
  );
  if (witness.wing.watch)
    units.push(guard("bridge", roomData.sentry, r.edition, witness.wing.watch));
  const label = roomData.lane;
  const fronts = [];
  const light = witness.depart;
  const result = {
    eligible: false,
    key: witness.key,
    from: stamp(witness),
    entered: now(),
    light,
    forewarned: witness.sent,
    fronts,
  };
  let elapsed = 0;
  // Start charging each person's real position in the single-file
  // queue. The lead can occupy the first clear turn on the approach.
  for (const [i, w] of crew.entries()) {
    const source = w.pos;
    const distance = 5 * i;
    assert.deepEqual(source, [6 + i, 5, 0]);
    const path = Array.from({ length: i + 1 }, (_, j) => [6 + i - j, 5, 0]);
    fronts.push({
      by: w.id,
      path,
      feet: distance,
      speed: w.a.p.speed,
      seconds: 6 * Math.ceil(distance / w.a.p.speed),
    });
  }
  const unitCosts = Array.from({ length: 4 }, () => 0);
  const phase = Array.from({ length: 4 }, () => 0);
  let first;
  for (let k = 0; k < label.length; k++) {
    const seen = [];
    for (const [i, w] of crew.entries()) {
      if (k >= i) {
        if (k > i) {
          const a = label[k - i - 1],
            b = label[k - i];
          assert.ok(board.adjacent(a, b));
          const cost = feet(rule, a, b, phase[i]);
          if (a[0] !== b[0] && a[1] !== b[1]) phase[i]++;
          unitCosts[i] += cost;
          fronts[i].path.push(b);
        }
        w.pos = label[k - i];
      } else w.pos = [6 + i - k, 5, 0];
      if (k >= i)
        for (const v of units) {
          const distance = feet(rule, v.point, w.pos);
          if (distance > 60 || !board.visible(v.point, w.pos)) continue;
          if (v.label === "Wolf" && r.edition === "MM" && light.keeper !== w.id)
            continue;
          seen.push([w.id, v.id, distance]);
        }
    }
    if (seen.length) {
      first = { step: k, seen };
      break;
    }
  }
  assert.ok(first && first.step >= 3, "contact still inside the earlier queue");
  for (const [i, f] of fronts.entries()) {
    f.feet += unitCosts[i];
    f.seconds = 6 * Math.ceil(f.feet / f.speed);
    elapsed = Math.max(elapsed, f.seconds);
  }
  clock.now += elapsed;
  const finish = (reason) => ({ ...result, reason, until: now() });
  if (now() >= 259200 || now() >= light.until)
    return finish("expired-on-approach");
  assert.equal(new Set(party.map((w) => w.pos.join())).size, 4);
  for (const w of party) {
    w.shield = false;
    w.dodge = false;
    w.attackSeen = false;
    if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
    if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
      w.h.ac = w.kit.baseAC;
      w.h.armorUntil = 0;
    }
  }
  const scene = {
    key: witness.key,
    arrival: r.arrival,
    now: now(),
    line: party.map(assets),
    roster: units,
    first,
    source: light,
    ...(boardData.emissary ? { emissary: boardData.emissary } : {}),
    ...(boardData.awaitClash ? { awaitClash: true } : {}),
    seed: face(r.seed, 1073741823, "1A-bridge-pools", 1),
  };
  const play = clash(ctx, scene, roomData);
  result.scene = scene;
  result.action = play;
  const v = finish(play.reason);
  if (next) next({ ...input, path: v });
  return v;
}
export function pools(j, cfg, next = null) {
  const name =
    process.env.H6_POLICY === "request" ? "leave-negotiation" : "leave-den";
  const prior = fetch(name, j),
    items = new Map();
  if (prior.some((z) => z.reason === "provisioned")) {
    const replay = convoy(j, cfg, (info) => {
      const i = info.record.key[1];
      items.set(i, east(info, prior[i], cfg, next));
    });
    assert.equal(stamp(replay), stamp(prior));
  }
  return prior.map(
    (v, i) =>
      items.get(i) ?? {
        key: v.key,
        from: stamp(v),
        eligible: false,
        reason: "before-bridge",
      },
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [folder, lo, hi] = process.argv.slice(2),
    cfg = JSON.parse(readFileSync(resolve(folder, "..", "sources.json")));
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(folder, j + ".gz"),
      gzipSync(JSON.stringify(pools(j, cfg)), { level: 1 }),
      { flag: "wx" },
    );
}
