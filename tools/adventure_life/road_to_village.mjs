// One living party from the verified road through the reported stair
// approach. Explicitly retain separate evidence for every earlier stop.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { gunzipSync, gzipSync } from "node:zlib";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { prepare } from "./west_arrival.mjs";
import { play } from "./western_crossing.mjs";
import { carry } from "./west_cover.mjs";
import { walkBack } from "./west_again.mjs";
import { crossing, stamp } from "./den_entry.mjs";
import { clash } from "./den_clash.mjs";
import { afterClash } from "./den_aid.mjs";
import { restOfParty } from "./den_terms.mjs";
import { inspect } from "./den_supply.mjs";
import { east } from "./den_pools.mjs";
import { go } from "./den_stairs.mjs";
import { escort } from "./den_escort.mjs";

function run(j, cfg) {
  const road = JSON.parse(
    gunzipSync(readFileSync(resolve(process.env.LC, "road-2", j + ".gz"))),
  ).rows;
  const states = new Map();
  const upper = prepare(j, (u, r, pass, seed) =>
    play(u, r, pass, seed, cfg, (ctx) => {
      const i = pass.key[1];
      assert.ok(!states.has(i));
      states.set(i, ctx);
    }),
  );
  // Finish each field's RNG context before starting the next. Never nest
  // scopes or move an adventurer from a different start into this one.
  return upper.map((west, i) => chain(j, i, west, road[i], states.get(i), cfg));
}
export function chain(j, i, west, raw, ctx, cfg) {
  const k = west.key;
  assert.ok(k[0] === j && k[1] === i);
  const row = { west },
    move = carry(west, raw);
  row.move = move;
  row.upper =
    move.reason === "awake-at-cover"
      ? walkBack(west, move, ctx, cfg, (v) => {
          ctx = v;
        })
      : {
          key: k,
          prior: stamp(move),
          eligible: false,
          reason: move.reason,
          at: move.at,
        };
  const atDoor = ["already-up", "returned-upper"].includes(row.upper.reason);
  if (!atDoor) return row;
  assert.equal(ctx.outcome.key, "upper");
  const den = cfg.den;
  const gate = crossing(null, null, ctx, west, row.upper, cfg);
  row.gate = gate;
  if (gate.reason !== "at-door") return row;
  const duel = clash(ctx, gate, den);
  row.phase = { ...gate, fight: duel };
  if (!["parley", "hearing"].includes(duel.reason)) return row;
  const treatment = afterClash(ctx, gate, den, duel);
  row.after = {
    key: k,
    eligible: false,
    prior: stamp(row.phase),
    reason: treatment.reason,
    care: treatment,
  };
  let battle;
  row.pact = restOfParty(ctx, gate, den, duel, treatment, (v) => {
    battle = v;
  });
  if (row.pact.reason !== "can-continue") return row;
  let depart;
  row.issued = inspect(
    battle,
    structuredClone(row.pact),
    west,
    (x) => {
      depart = x;
    },
    cfg,
  );
  if (row.issued.reason !== "provisioned") return row;
  let moving;
  row.water = east(depart, structuredClone(row.issued), cfg, (x) => {
    moving = x;
  });
  if (row.water.reason !== "cleared") return row;
  let end;
  row.high = go(moving, structuredClone(row.water), cfg, (x) => {
    end = x;
  });
  if (
    row.high.reason === "cleared" &&
    row.high.action.ranks.some(([who, hp]) => who === "Klarg" && !hp) &&
    row.high.after.some((t) => t.hp > 0 && !t.dead)
  )
    row.home = escort(end, structuredClone(row.high), cfg);
  return row;
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dir, a, b] = process.argv.slice(2);
  const cfg = JSON.parse(readFileSync(resolve(dir, "..", "sources.json")));
  for (let j = +a; j < +b; j++)
    writeFileSync(
      resolve(dir, j + ".gz"),
      gzipSync(JSON.stringify(run(j, cfg)), { level: 1 }),
      { flag: "wx" },
    );
}
